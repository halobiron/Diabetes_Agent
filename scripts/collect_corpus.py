"""Làm mới nguồn và đoạn bằng chứng của KB trong Neo4j từ web/PDF.

Neo4j là nguồn sự thật của tri thức; artifacts/kb_diabet.cypher là bản seed trong Git.
Script đọc data/corpus/sources.json, tải từng nguồn (cache HTML/PDF ở data/corpus/.cache),
làm sạch và chia đoạn. Mỗi đoạn có ID ổn định theo nội dung: ev-<nguồn>-<8 ký tự sha256>.
Thực thể và quan hệ tuyển chọn được đọc lại từ Neo4j và giữ nguyên. Quan hệ trỏ tới đoạn
không còn tồn tại được báo cáo. Nếu quan hệ nào mất hết bằng chứng thì script dừng, không nạp.

Dùng:
  python scripts/collect_corpus.py                       # tải + xử lý + nạp Neo4j
  python scripts/collect_corpus.py --dry-run             # xử lý và kiểm tra với KB trong Neo4j
  python scripts/collect_corpus.py --only who-diabetes   # thử một nguồn, không nạp
  python scripts/collect_corpus.py --drop-unsupported    # bỏ quan hệ mất hết bằng chứng rồi nạp

Sau khi nạp, chạy scripts/export_kb_cypher.py để cập nhật artifacts/kb_diabet.cypher.
"""

import argparse
import datetime
import json
import re
import sys
import unicodedata
import urllib.parse
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.config import get_settings  # noqa: E402
from tools.neo4j_kb import (  # noqa: E402
    SOURCE_LANGUAGES,
    KnowledgeBaseError,
    KnowledgeGraph,
    create_driver,
    evidence_id,
    rebase_relations,
    relation_name,
    validate_kb,
)

ROOT = Path(__file__).resolve().parent.parent
CORPUS_DIR = ROOT / "data" / "corpus"
CACHE_DIR = CORPUS_DIR / ".cache"
HEADERS = {"User-Agent": "Mozilla/5.0 (healthcare-agent-system corpus collector; educational use)"}
TIMEOUT = 60

MIN_CHARS = 150  # đoạn ngắn hơn sẽ được gộp vào đoạn kế
TARGET_CHARS = 700  # độ dài đoạn mong muốn
MAX_CHARS = 1100  # đoạn dài hơn sẽ bị tách theo câu
NOISE_MAX_CHARS = 220  # chỉ coi là quảng cáo/điều hướng khi đoạn ngắn hơn mức này
LANGUAGE_SAMPLE_CHARS = 20000  # độ dài văn bản dùng để kiểm tra ngôn ngữ của nguồn


class Rules(NamedTuple):
    """Luật làm sạch của một ngôn ngữ. Mỗi mã trong SOURCE_LANGUAGES phải có mục trong RULES."""

    noise: re.Pattern  # dòng quảng cáo / điều hướng của trang web (chỉ bỏ dòng ngắn)
    end: re.Pattern  # mở đầu phần cuối bài (tài liệu tham khảo, kêu gọi đặt lịch...)
    promo: re.Pattern  # câu quảng cáo dịch vụ hoặc tiểu sử tác giả: bỏ từng câu
    boilerplate: re.Pattern | None = None  # phần đầu văn bản hành chính, bỏ khỏi đoạn


def _alternatives(*parts):
    return re.compile("(" + "|".join(parts) + ")", re.IGNORECASE)


# Thành phần tiếng Anh vốn đã áp dụng cho mọi nguồn (trang tiếng Việt cũng có "Follow", "Cookie").
_COMMON_NOISE = (
    r"follow",
    r"subscribe",
    r"share (this|on)",
    r"cookie",
    r"read more",
    r"related (articles|topics)",
)

RULES = {
    "vi": Rules(
        noise=_alternatives(
            r"đặt lịch",
            r"đặt hẹn",
            r"hotline",
            r"liên hệ",
            r"xem thêm",
            r"bài viết liên quan",
            r"tải app",
            r"fanpage",
            r"gói (khám|tầm soát)",
            r"vinmec (là|có|cung cấp)",
            r"trung tâm tiêm chủng",
            r"bài viết (này )?được (viết|tham vấn|tư vấn)",
            r"tham vấn chuyên môn",
            r"tư vấn chuyên môn",
            *_COMMON_NOISE,
        ),
        end=re.compile(
            r"^(tài liệu tham khảo|nguồn tham khảo|nguồn:|references?|để đặt lịch)", re.IGNORECASE
        ),
        promo=_alternatives(
            r"vinmec",
            r"gói (sàng lọc|khám|dịch vụ)",
            r"(thạc sĩ|tiến sĩ|ths|ts)\.?\s*,?\s*(bác sĩ|bs)",
            r"bài viết (được )?(bởi|tham khảo)",
            r"kinh nghiệm (trong|làm việc)",
            r"hội thảo trong",
            r"thảo dược",
            r"sản phẩm hỗ trợ kiểm soát",
        ),
        boilerplate=re.compile(
            r"CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM\s*Độc lập\s*-\s*Tự do\s*-\s*Hạnh phúc\s*"
        ),
    ),
    "en": Rules(
        noise=_alternatives(
            r"newsletter",
            r"advertisement",
            r"all rights reserved",
            r"privacy policy",
            r"terms of (use|service)",
            r"copyright",
            "©",
            *_COMMON_NOISE,
        ),
        end=re.compile(r"^(references?|further reading|bibliography|see also)\b", re.IGNORECASE),
        promo=_alternatives(
            r"medically reviewed by",
            r"written by",
            r"about the authors?",
            r"board-certified",
        ),
    ),
}
assert set(RULES) == SOURCE_LANGUAGES, "mỗi ngôn ngữ nguồn cần một bộ luật làm sạch"


def fetch(url, cache_name, binary=False):
    """Tải url, dùng cache nếu có. Có kiểm tra TLS đầy đủ."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / cache_name
    if path.exists() and path.stat().st_size:
        return path.read_bytes() if binary else path.read_text(encoding="utf-8")
    parts = urllib.parse.urlsplit(url)
    safe = urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc, urllib.parse.quote(parts.path), parts.query, "")
    )
    response = requests.get(safe, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    if binary:
        path.write_bytes(response.content)
        return response.content
    response.encoding = response.apparent_encoding if not response.encoding else response.encoding
    path.write_text(response.text, encoding="utf-8")
    return response.text


# Ligature PDF hay sinh ra khi trích văn bản; chỉ đổi các ký tự này vì NFKC còn đổi cả ½ thành 1⁄2
# và … thành ..., làm sai nội dung y khoa.
LIGATURES = str.maketrans(
    {
        "\ufb00": "ff",
        "\ufb01": "fi",
        "\ufb02": "fl",
        "\ufb03": "ffi",
        "\ufb04": "ffl",
        "\ufb05": "st",
        "\ufb06": "st",
        "\u00a0": " ",
        "\u00ad": None,
        "\u200b": None,
        "\ufeff": None,
    }
)


def clean_text(text):
    """Đưa văn bản về một dạng Unicode duy nhất trước khi lọc và chia đoạn.

    Chữ có dấu tách rời (NFD) được ghép lại (NFC) và ligature PDF được tách ra, nên regex lọc
    nội dung, so khớp thuật ngữ và sha256 của ID đoạn không phụ thuộc vào cách từng nguồn mã hóa.
    Văn bản đã ở dạng NFC không có ligature (toàn bộ corpus hiện tại) không đổi, nên ID đoạn hiện
    có được giữ nguyên.
    """
    text = unicodedata.normalize("NFC", text).translate(LIGATURES)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def web_blocks(html, selector=None):
    """Trả về danh sách (kind, text) với kind là 'h' (tiêu đề) hoặc 'p' (đoạn văn)."""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript"]):
        tag.decompose()
    root = None
    for candidate in filter(None, [selector, "div.detail-content", "article", "main"]):
        root = soup.select_one(candidate)
        if root and len(root.get_text(strip=True)) > 500:
            break
        root = None
    root = root or soup.body
    blocks = []
    for el in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "tr"]):
        if el.name != "tr" and el.find_parent("table"):
            continue  # nội dung bảng đã được đọc theo từng hàng
        if el.name == "p" and el.find_parent("li"):
            continue  # đã nằm trong mục danh sách
        if el.name == "tr":
            cells = [clean_text(c.get_text(" ", strip=True)) for c in el.find_all(["th", "td"])]
            text = " | ".join(c for c in cells if c)
            kind = "p" if len(cells) > 1 else None
            if kind and text:
                blocks.append(("t", text))
            continue
        text = clean_text(el.get_text(" ", strip=True))
        if not text:
            continue
        if el.name in ("h1", "h2", "h3", "h4"):
            blocks.append(("h", text))
        elif el.name == "li":
            blocks.append(("li", text))
        else:
            blocks.append(("p", text))
    return merge_lists(blocks)


def merge_lists(blocks):
    """Gộp các mục danh sách liên tiếp (vd triệu chứng) thành một khối, nối vào câu dẫn nếu có."""
    merged, items = [], []

    def flush_items():
        if not items:
            return
        joined = "; ".join(items)
        if merged and merged[-1][0] == "p" and merged[-1][1].rstrip().endswith(":"):
            merged[-1] = ("p", f"{merged[-1][1]} {joined}.")
        else:
            merged.append(("p", joined + "."))
        items.clear()

    for kind, text in blocks:
        if kind == "li":
            items.append(text.rstrip(".;"))
        else:
            flush_items()
            # hàng bảng: giữ nguyên là một đoạn riêng, không gộp với đoạn khác
            merged.append(("p", text) if kind == "t" else (kind, text))
    flush_items()
    return merged


PDF_LAYOUTS = ("plain", "article")
# Bố cục "article" (PDF xuất từ một trang web, xem scripts/export_corpus_pdf.py): tiêu đề lớn hơn
# chữ thân bài, chân trang và ghi chú nhỏ hơn, đoạn văn kết thúc bằng dòng ngắn.
HEADING_RATIO = 1.15  # dòng có cỡ chữ từ 115% cỡ thân bài trở lên là tiêu đề
SMALL_RATIO = 0.95  # dòng nhỏ hơn 95% cỡ thân bài là chân trang / ghi chú, bỏ qua
EDGE_LINES = 2  # chân trang / đầu trang chỉ được tìm trong số dòng đầu và cuối mỗi trang
SHORT_LINE_RATIO = (
    0.75  # dòng ngắn hơn 75% độ dài dòng đầy (phân vị 90) và kết thúc câu là hết đoạn
)
PARAGRAPH_END = re.compile(r"[.!?:;…][\"')\]]?$")


def pdf_page_lines(page):
    """Các dòng của một trang PDF dưới dạng (văn bản đã làm sạch, cỡ chữ chiếm đa số của dòng).

    Văn bản giống `extract_text()`; `visitor_text` cho thêm cỡ chữ từng đoạn. Trong PDF xuất từ
    HTML, dấu gạch nối "-" được trích ra thành gạch nối mềm (U+00AD) nên đổi lại thành "-"
    (nếu để `clean_text` xóa, "HDL-C" sẽ thành "HDLC").
    """
    pieces = []

    def visit(text, _cm, _tm, _font, size):
        if text:
            pieces.append((text.replace("­", "-"), size))

    page.extract_text(visitor_text=visit)
    full = "".join(text for text, _ in pieces)
    char_sizes = [size for text, size in pieces for _ in text]
    lines, offset = [], 0
    for raw in full.split("\n"):
        sizes = [s for c, s in zip(raw, char_sizes[offset : offset + len(raw)]) if not c.isspace()]
        offset += len(raw) + 1
        size = max(set(sizes), key=sizes.count) if sizes else None
        lines.append((clean_text(raw), size))
    return lines


def repeated_edge_lines(pages):
    """Chỉ số các dòng đầu/cuối trang lặp lại (bỏ chữ số) ở ít nhất nửa số trang: chân trang, số trang.

    Chỉ xét dòng nằm sát mép trang để câu ngắn lặp lại ngẫu nhiên trong thân bài không bị xóa.
    """
    if len(pages) < 2:
        return [set() for _ in pages]

    def edges(lines):
        filled = [i for i, (text, _) in enumerate(lines) if text]
        if len(filled) <= 2 * EDGE_LINES:
            return []  # trang quá ngắn: không phân biệt được chân trang với nội dung
        return filled[:EDGE_LINES] + filled[-EDGE_LINES:]

    key = lambda text: re.sub(r"\d+", "#", text)  # noqa: E731
    seen = {}
    for lines in pages:
        for k in {key(lines[i][0]) for i in edges(lines)}:
            seen[k] = seen.get(k, 0) + 1
    needed = max(2, len(pages) / 2)
    return [{i for i in edges(lines) if seen[key(lines[i][0])] >= needed} for lines in pages]


def join_wrapped(lines):
    """Nối các dòng của một đoạn; dòng bị ngắt sau dấu gạch nối ("middle-" / "income") nối liền."""
    text = ""
    for line in lines:
        if text.endswith("-") and text[-2:-1].isalpha() and line[:1].islower():
            text += line
        else:
            text = f"{text} {line}" if text else line
    return text


def pdf_article_blocks(pages, rules=None):
    """Khối (kind, text) của PDF dạng bài viết: tiêu đề theo cỡ chữ, bỏ chân trang, tách đoạn.

    Dòng quảng cáo hoặc mốc cuối bài (theo `rules` của ngôn ngữ) luôn mở đầu một đoạn mới, nếu không
    dòng ghi tác giả (không có dấu chấm cuối) dính vào đoạn kế và cả hai bị bỏ cùng nhau.
    """
    sizes = {}
    for lines in pages:
        for text, size in lines:
            if size:
                sizes[size] = sizes.get(size, 0) + len(text)
    if not sizes:
        return []
    body = max(sizes, key=sizes.get)
    lengths = sorted(len(t) for lines in pages for t, s in lines if t and s == body)
    full_line = lengths[int(0.9 * (len(lengths) - 1))] if lengths else 0
    repeated = repeated_edge_lines(pages)

    blocks, paragraph, heading, heading_size = [], [], [], []
    boilerplate = False  # đoạn đang gom bắt đầu bằng dòng quảng cáo / mốc cuối bài

    def flush_paragraph():
        nonlocal boilerplate
        if paragraph:
            blocks.append(("p", join_wrapped(paragraph)))
            paragraph.clear()
        boilerplate = False

    def flush_heading():
        if heading:
            blocks.append(("h", " ".join(heading)))
            heading.clear()
            heading_size.clear()

    for number, lines in enumerate(pages):
        for index, (text, size) in enumerate(lines):
            if not text or index in repeated[number] or size is None:
                continue
            if size < body * SMALL_RATIO or re.fullmatch(r"[_\-\d\s]+", text):
                continue
            if size >= body * HEADING_RATIO:
                flush_paragraph()
                if heading_size and heading_size[0] != size:
                    flush_heading()  # tiêu đề cấp khác (vd tiêu đề bài rồi tới mục 1) là khối riêng
                heading.append(text)
                heading_size[:] = [size]
                continue
            flush_heading()
            if rules and (rules.end.match(text) or is_noise(text, rules)):
                flush_paragraph()
                boilerplate = True
            paragraph.append(text)
            short = len(text) < SHORT_LINE_RATIO * full_line
            # Đoạn quảng cáo thường không có dấu chấm cuối: dòng ngắn là đủ để kết thúc.
            if short and (boilerplate or PARAGRAPH_END.search(text)):
                flush_paragraph()
    flush_heading()
    flush_paragraph()
    return blocks


def pdf_blocks(data, layout="plain", rules=None):
    """Khối (kind, text) của một PDF. `layout`: "plain" (văn bản hành chính, chỉ có đoạn văn) hoặc
    "article" (PDF xuất từ web: có tiêu đề theo cỡ chữ, chân trang, ghi chú nhỏ).
    `rules`: bộ luật làm sạch của ngôn ngữ nguồn, chỉ dùng cho "article"."""
    import logging
    from io import BytesIO

    from pypdf import PdfReader

    if layout not in PDF_LAYOUTS:
        raise ValueError(f"pdf_layout {layout!r} không hợp lệ (có: {', '.join(PDF_LAYOUTS)})")
    logging.getLogger("pypdf").setLevel(logging.ERROR)  # font nhúng sinh nhiều cảnh báo vô hại
    reader = PdfReader(BytesIO(data))
    if layout == "article":
        return pdf_article_blocks([pdf_page_lines(page) for page in reader.pages], rules)
    blocks = []
    for page in reader.pages:
        raw = (page.extract_text() or "").replace("­", "-")
        # PDF ngắt dòng cứng: nối các dòng thuộc cùng một đoạn.
        paragraph = []
        for line in raw.splitlines():
            line = clean_text(line)
            if not line or re.fullmatch(r"[_\-\d\s]+", line):
                if paragraph:
                    blocks.append(("p", " ".join(paragraph)))
                    paragraph = []
                continue
            paragraph.append(line)
            if re.search(r"[.:;]$", line) and len(line) < 60:
                blocks.append(("p", " ".join(paragraph)))
                paragraph = []
        if paragraph:
            blocks.append(("p", " ".join(paragraph)))
    return blocks


def split_long(text):
    """Tách đoạn quá dài theo câu, không cắt giữa số/đơn vị (vd 6,5%, 126 mg/dL)."""
    sentences = re.split(r"(?<=[.!?;])\s+(?=[A-ZÀ-Ỹ0-9•\-])", text)
    chunks, current = [], ""
    for sentence in sentences:
        if current and len(current) + len(sentence) + 1 > TARGET_CHARS:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        chunks.append(current)
    return chunks


SENTENCE_SPLIT = re.compile(r"(?<=[.!?;])\s+(?=[A-ZÀ-Ỹ0-9•\-])")


def strip_promo(text, rules):
    """Bỏ phần đầu hành chính và từng câu quảng cáo, giữ phần y khoa còn lại trong đoạn."""
    if rules.boilerplate:
        text = rules.boilerplate.sub("", text)
    kept = [x for x in SENTENCE_SPLIT.split(text) if not rules.promo.search(x)]
    return " ".join(kept).strip()


def is_noise(text, rules):
    """Dòng quảng cáo / điều hướng: khớp luật `noise` và đủ ngắn."""
    return len(text) < NOISE_MAX_CHARS and bool(rules.noise.search(text))


def to_passages(blocks, lang):
    """Gộp các khối thành passage kèm tên mục (heading gần nhất), theo luật của ngôn ngữ `lang`."""
    rules = RULES[lang]
    cleaned, section = [], ""
    for kind, text in blocks:
        if kind == "h":
            if rules.end.match(text):
                break
            section = text
            continue
        if rules.end.match(text):
            break
        if is_noise(text, rules):
            continue
        text = strip_promo(text, rules)
        if len(text) < 25:
            continue
        cleaned.append((section, text))

    passages, buffer, buffer_section = [], "", ""

    def flush():
        nonlocal buffer, buffer_section
        if len(buffer) >= MIN_CHARS or (buffer and not passages):
            passages.append((buffer_section, buffer))
        elif buffer and passages:
            prev_section, prev_text = passages[-1]
            passages[-1] = (prev_section, f"{prev_text} {buffer}")
        buffer, buffer_section = "", ""

    for section, text in cleaned:
        if buffer and (section != buffer_section or len(buffer) >= TARGET_CHARS):
            flush()
        buffer_section = buffer_section or section
        buffer = f"{buffer} {text}".strip()
    flush()

    result = []
    for section, text in passages:
        pieces = split_long(text) if len(text) > MAX_CHARS else [text]
        result.extend((section, piece) for piece in pieces)
    return result


@lru_cache(maxsize=1)
def language_detector():
    """Bộ phát hiện ngôn ngữ chỉ xét các ngôn ngữ của corpus, nên kết quả ổn định giữa các lần chạy."""
    from lingua import IsoCode639_1, LanguageDetectorBuilder

    codes = [getattr(IsoCode639_1, code.upper()) for code in sorted(SOURCE_LANGUAGES)]
    return LanguageDetectorBuilder.from_iso_codes_639_1(*codes).build()


def detect_language(text):
    """Mã ngôn ngữ ('vi', 'en') chiếm ưu thế trong `text`, hoặc None nếu không xác định được."""
    language = language_detector().detect_language_of(text)
    return language.iso_code_639_1.name.lower() if language else None


def declared_language(source):
    """`lang` khai báo trong sources.json; báo lỗi nếu thiếu hoặc chưa có luật làm sạch."""
    declared = source.get("lang")
    if declared not in SOURCE_LANGUAGES:
        raise ValueError(
            f"lang {declared!r} chưa hỗ trợ (có: {', '.join(sorted(SOURCE_LANGUAGES))})"
        )
    return declared


def check_language(declared, passages):
    """Báo lỗi nếu nội dung đã tải không phải ngôn ngữ khai báo.

    Khai báo sai sẽ áp sai luật lọc và gắn nhãn sai ngôn ngữ trong câu trả lời, nên dừng thay vì nạp.
    """
    sample = "\n".join(text for _, text in passages)[:LANGUAGE_SAMPLE_CHARS]
    detected = detect_language(sample)
    if detected != declared:
        raise ValueError(f"khai báo lang={declared} nhưng nội dung là {detected}")


def process(source):
    cache_ext = "pdf" if source["type"] == "pdf" else "html"
    cache_name = f"{source['id']}.{cache_ext}"
    lang = declared_language(source)
    layout = source.get("pdf_layout", "plain")
    if source.get("pdf_file"):
        # Trang web đã xuất thành PDF cục bộ: đọc PDF thay vì tải và phân tích HTML.
        path = ROOT / source["pdf_file"]
        if not path.is_file():
            raise FileNotFoundError(f"{path} chưa có; chạy scripts/export_corpus_pdf.py để tạo")
        blocks = pdf_blocks(path.read_bytes(), layout, RULES[lang])
    elif source["type"] == "pdf":
        blocks = pdf_blocks(fetch(source["url"], cache_name, binary=True), layout, RULES[lang])
    else:
        blocks = web_blocks(fetch(source["url"], cache_name), source.get("selector"))
    passages = to_passages(blocks, lang)
    check_language(lang, passages)
    evidence, seen = [], set()
    for section, text in passages:
        item_id = evidence_id(source["id"], text)
        if item_id in seen:  # đoạn trùng nội dung trong cùng nguồn
            continue
        seen.add(item_id)
        evidence.append(
            {
                "id": item_id,
                "source": source["id"],
                "section": section or source["title"],
                "text": text,
                "lang": lang,
            }
        )
    return evidence


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--only", nargs="*", help="chỉ xử lý các source id này (không nạp Neo4j)")
    parser.add_argument("--dry-run", action="store_true", help="xử lý và kiểm tra, không nạp Neo4j")
    parser.add_argument(
        "--drop-unsupported",
        action="store_true",
        help="bỏ các quan hệ không còn đoạn bằng chứng nào thay vì dừng",
    )
    args = parser.parse_args()

    manifest = json.loads((CORPUS_DIR / "sources.json").read_text(encoding="utf-8"))
    sources = [s for s in manifest["sources"] if not args.only or s["id"] in args.only]

    passages, failed = [], []
    for source in sources:
        try:
            found = process(source)
            if not found:
                raise ValueError("không trích được nội dung")
        except Exception as exc:  # một nguồn lỗi không làm hỏng cả corpus
            failed.append(source["id"])
            print(f"[LỖI] {source['id']}: {exc}", file=sys.stderr)
            continue
        print(f"[OK ] {source['id']:<30} {len(found):>3} đoạn")
        passages.extend(found)

    # Nạp thiếu nguồn rồi prune sẽ xóa dữ liệu cũ của nguồn lỗi, nên dừng sớm.
    if args.only or failed or not passages:
        print(
            "Không nạp Neo4j (chạy một phần, có nguồn lỗi hoặc không có dữ liệu).", file=sys.stderr
        )
        return 1 if failed or not passages else 0

    settings = get_settings()
    driver = create_driver(settings)
    try:
        graph_db = KnowledgeGraph(driver, settings.neo4j_database)
        try:
            current = graph_db.export_kb()
        except KnowledgeBaseError as exc:
            print(f"[LỖI] {exc}", file=sys.stderr)
            return 1

        new_ids = {p["id"] for p in passages}
        old_ids = {e["id"] for e in current["evidence"]}
        print(
            f"Đoạn bằng chứng: {len(new_ids)} ({len(new_ids - old_ids)} mới, {len(old_ids - new_ids)} bị bỏ)"
        )

        relations, dropped, unsupported = rebase_relations(current["relations"], new_ids)
        for name, missing in dropped.items():
            print(f"[CẢNH BÁO] {name}: mất bằng chứng {', '.join(missing)}", file=sys.stderr)
        if unsupported:
            names = ", ".join(relation_name(r) for r in unsupported)
            if not args.drop_unsupported:
                print(
                    f"[LỖI] Quan hệ không còn bằng chứng: {names}. Gắn lại evidence_ids trong Neo4j "
                    "hoặc chạy lại với --drop-unsupported.",
                    file=sys.stderr,
                )
                return 1
            print(f"[CẢNH BÁO] Bỏ quan hệ không còn bằng chứng: {names}", file=sys.stderr)

        kb = {
            "version": "corpus-" + datetime.date.today().isoformat(),
            "sources": [
                {k: s[k] for k in ("id", "title", "publisher", "year", "url", "lang") if k in s}
                for s in sources
            ],
            "entities": current["entities"],
            "evidence": [{k: p[k] for k in ("id", "source", "section", "text")} for p in passages],
            "relations": relations,
        }
        try:
            validate_kb(kb)
        except KnowledgeBaseError as exc:
            print(f"[LỖI] KB không hợp lệ: {exc}", file=sys.stderr)
            return 1
        if args.dry_run:
            print(
                f"KB hợp lệ: {len(passages)} đoạn, {len(relations)} quan hệ. --dry-run: không nạp Neo4j."
            )
            return 0

        graph_db.load(kb)
        print("Đã nạp vào Neo4j:", graph_db.stats())
        print("Chạy scripts/export_kb_cypher.py để cập nhật artifacts/kb_diabet.cypher.")
    finally:
        driver.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
