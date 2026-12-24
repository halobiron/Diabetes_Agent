"""Làm mới nguồn và đoạn bằng chứng của KB trong Neo4j từ web/PDF.

Neo4j là nguồn sự thật của tri thức; artifacts/kb_diabet.cypher là bản seed trong Git.
Script đọc data/corpus/sources.json, tải từng nguồn (cache HTML/PDF ở data/corpus/.cache),
làm sạch và chia đoạn. Mỗi đoạn có ID ổn định theo nội dung: ev-<nguồn>-<8 ký tự sha256>.
Đoạn tiếng Anh được dịch máy sang tiếng Việt chỉ để tìm kiếm (tools/translation.py); đoạn
không đổi thì dùng lại bản dịch đang có trong Neo4j.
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


# Luật làm sạch dùng chung cho mọi nguồn. Phần thừa chỉ có ở một bài thì khai báo bằng `exclude`
# trong sources.json, không thêm vào đây.
NOISE = re.compile(r"xem thêm|^(🏥|📞|website:)", re.IGNORECASE)  # dòng điều hướng, liên hệ
END = re.compile(  # mở đầu phần cuối bài
    r"^(nguồn tham khảo|references?|để đặt lịch|hệ thống bệnh viện"
    r"|bệnh viện nguyễn tri phương - |xem thêm:?$)",
    re.IGNORECASE,
)
PROMO = re.compile(  # câu quảng cáo hoặc tiểu sử tác giả: bỏ từng câu
    r"vinmec|quý khách|(thạc sĩ|tiến sĩ|ths|ts)\.?\s*,?\s*(bác sĩ|bs)", re.IGNORECASE
)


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


def clean_text(text):
    """Ghép dấu tách rời (NFD) về NFC và gộp khoảng trắng.

    Nhờ vậy regex lọc và sha256 của ID đoạn không phụ thuộc vào cách từng nguồn mã hóa chữ.
    Không dùng NFKC: nó đổi ½ thành 1⁄2 và … thành ..., làm sai nội dung y khoa.
    """
    return re.sub(r"[ \t\u00a0]+", " ", unicodedata.normalize("NFC", text)).strip()


# Số chú thích tài liệu tham khảo đứng sau dấu câu hoặc sau một từ; "kg/m²", "10⁹" thì không.
FOOTNOTE_ANCHOR = re.compile(r"(?:[.,;:!?)]|[^\W\d_]{3})\s*$")


def drop_page_furniture(root):
    """Bỏ mục lục (mục danh sách chỉ là liên kết trong trang) và số chú thích trong `<sup>`."""
    for item in root.find_all("li"):
        link = item.find("a", href=re.compile("^#"))
        if link and link.get_text(strip=True) == item.get_text(strip=True):
            item.decompose()
    for sup in root.find_all("sup"):
        before = sup.find_previous(string=True)
        if re.fullmatch(r"[\d,\s–-]+", sup.get_text()) and FOOTNOTE_ANCHOR.search(before or ""):
            sup.decompose()


def web_blocks(html, selector=None, exclude=None):
    """Trả về danh sách (kind, text) với kind là 'h' (tiêu đề) hoặc 'p' (đoạn văn).

    Đoạn văn, mục danh sách hoặc hàng bảng khớp `exclude` (regex) bị bỏ trước khi gộp.
    """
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
    drop_page_furniture(root)
    blocks = []
    for el in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "tr"]):
        if el.name != "tr" and el.find_parent("table"):
            continue  # nội dung bảng đã được đọc theo từng hàng
        if el.name == "p" and el.find_parent("li"):
            continue  # đã nằm trong mục danh sách
        if el.name == "tr":
            cells = [clean_text(c.get_text(" ", strip=True)) for c in el.find_all(["th", "td"])]
            text = " | ".join(c for c in cells if c)
            if len(cells) > 1 and text and not (exclude and re.search(exclude, text)):
                blocks.append(("t", text))
            continue
        text = clean_text(el.get_text(" ", strip=True))
        if not text:
            continue
        if el.name in ("h1", "h2", "h3", "h4"):
            blocks.append(("h", text))
        elif exclude and re.search(exclude, text):
            continue
        elif el.name == "li":
            blocks.append(("li", text))
        else:
            blocks.append(("p", text))
    return merge_lists(blocks)


PUBMED_API = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&retmode=xml&id="


def pubmed_blocks(xml, sections=None, exclude=None):
    """Từng câu trong tóm tắt của một bài báo; `sections` chọn phần (RESULTS, CONCLUSIONS...)."""
    parts = BeautifulSoup(xml, "xml").find_all("AbstractText")
    return [
        ("p", sentence)
        for part in parts
        if not sections or part.get("Label") in sections
        for sentence in SENTENCE_SPLIT.split(clean_text(part.get_text()))
        if not (exclude and re.search(exclude, sentence))
    ]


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


PDF_MARGIN = 0.06  # phần chiều cao trang ở mép trên và dưới dành cho đầu/chân trang, số trang
PDF_MIN_FONT = 10.5  # chữ nhỏ hơn là chú thích, số phiên bản, lời miễn trừ
PDF_HEADING_FONT = 16  # chữ lớn hơn, hoặc cả dòng in đậm, là tiêu đề
PDF_BULLET = re.compile(r"^(?:[»•\-+*]|[a-zđ]\)|\d+(?:\.\d+)*\.)(?:\s+|$)")
# Font của QĐ 5481 mất chữ "ỡ" khi trích, để lại khoảng trắng: "dinh dư ng", "ngư ng", "m  động vật".
PDF_LOST_LETTER = re.compile(r"(?<=[dDg]ư) (?=ng\b)|(?<=\bm) (?=[ ,])")


def pdf_blocks(data, pages=None, exclude=None):
    """Khối (kind, text) của PDF: tiêu đề 'h' và đoạn văn 'p', như `web_blocks`.

    `pages` là danh sách trang cần đọc (đếm từ 1); bỏ trống là đọc hết. Dòng tiêu đề và đoạn văn
    khớp `exclude` bị bỏ.
    """
    import pymupdf

    blocks = []
    kind, parts = "p", []

    def flush():
        nonlocal kind, parts
        text = clean_text(" ".join(parts))
        if text and not (exclude and re.search(exclude, text)):
            # mục có danh sách con ("Nguồn gốc:") là câu dẫn, để merge_lists nối danh sách vào nó
            blocks.append(("p" if kind == "li" and text.endswith(":") else kind, text))
        kind, parts = "p", []

    with pymupdf.open(stream=data, filetype="pdf") as document:
        previous = 0
        for number in pages or range(1, len(document) + 1):
            if number != previous + 1:
                flush()  # đã bỏ qua trang ở giữa nên câu không nối tiếp
            previous = number
            page = document[number - 1]
            margin = page.rect.height * PDF_MARGIN
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    spans = [span for span in line["spans"] if span["text"].strip()]
                    raw = "".join(span["text"] for span in line["spans"])
                    text = clean_text(PDF_LOST_LETTER.sub("ỡ", re.sub(r"[\x00-\x1f]", " ", raw)))
                    in_margin = (
                        line["bbox"][1] < margin or line["bbox"][3] > page.rect.height - margin
                    )
                    if not text or text.isdigit() or in_margin:
                        continue
                    size = max(span["size"] for span in spans)
                    bullet = PDF_BULLET.match(text)
                    if size < PDF_MIN_FONT and not bullet:
                        continue
                    bold = all(span["flags"] & pymupdf.TEXT_FONT_BOLD for span in spans)
                    if bold or size > PDF_HEADING_FONT:
                        if exclude and re.search(exclude, text):
                            continue
                        if kind != "h" or bullet:
                            flush()
                            kind = "h"
                        parts.append(text)
                        continue
                    ended = parts and parts[-1][-1] in ".:;!?" and text[0].isupper()
                    if kind == "h" or bullet or ended:
                        flush()
                    if bullet:
                        kind, text = "li", text[bullet.end() :]
                    if text:
                        parts.append(text)
    flush()
    return merge_lists(blocks)


SENTENCE_SPLIT = re.compile(r"(?<=[.!?;])\s+(?=[A-ZÀ-Ỹ0-9•\-])")


def split_long(text):
    """Tách đoạn quá dài theo câu, không cắt giữa số/đơn vị (vd 6,5%, 126 mg/dL)."""
    sentences = SENTENCE_SPLIT.split(text)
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


def strip_promo(text):
    """Bỏ từng câu quảng cáo, giữ phần y khoa còn lại trong đoạn."""
    return " ".join(x for x in SENTENCE_SPLIT.split(text) if not PROMO.search(x)).strip()


def to_passages(blocks):
    """Gộp các khối thành passage kèm tên mục (heading gần nhất)."""
    cleaned, section = [], ""
    for kind, text in blocks:
        if kind == "h":
            if END.match(text):
                break
            section = text
            continue
        if END.match(text):
            break
        if len(text) < NOISE_MAX_CHARS and NOISE.search(text):
            continue
        text = strip_promo(text)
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
    """`lang` khai báo trong sources.json; báo lỗi nếu thiếu hoặc chưa hỗ trợ."""
    declared = source.get("lang")
    if declared not in SOURCE_LANGUAGES:
        raise ValueError(
            f"lang {declared!r} chưa hỗ trợ (có: {', '.join(sorted(SOURCE_LANGUAGES))})"
        )
    return declared


def check_language(declared, passages):
    """Báo lỗi nếu nội dung đã tải không phải ngôn ngữ khai báo.

    Khai báo sai sẽ gắn nhãn sai ngôn ngữ trong câu trả lời, nên dừng thay vì nạp.
    """
    sample = "\n".join(text for _, text in passages)[:LANGUAGE_SAMPLE_CHARS]
    detected = detect_language(sample)
    if detected != declared:
        raise ValueError(f"khai báo lang={declared} nhưng nội dung là {detected}")


def process(source):
    cache_ext = {"pdf": "pdf", "pubmed": "xml"}.get(source["type"], "html")
    cache_name = f"{source['id']}.{cache_ext}"
    lang = declared_language(source)
    if source["type"] == "pdf":
        data = fetch(source["url"], cache_name, binary=True)
        blocks = pdf_blocks(data, source.get("pages"), source.get("exclude"))
    elif source["type"] == "pubmed":  # trang PubMed chặn tải tự động; NCBI có API cho việc này
        xml = fetch(PUBMED_API + source["url"].rstrip("/").rsplit("/", 1)[-1], cache_name)
        blocks = pubmed_blocks(xml, source.get("sections"), source.get("exclude"))
    else:
        html = fetch(source["url"], cache_name)
        blocks = web_blocks(html, source.get("selector"), source.get("exclude"))
    passages = to_passages(blocks)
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


def add_translations(passages, current):
    """Gắn bản dịch máy cho các đoạn không phải tiếng Việt, dùng lại bản dịch đã lưu."""
    foreign = [p for p in passages if p["lang"] != "vi"]
    known = {e["id"]: e for e in current if e.get("text_vi")}
    missing = [p for p in foreign if p["id"] not in known]
    if missing:
        from tools.translation import Translator

        Translator().add_vietnamese(missing)
    for passage in foreign:
        if passage["id"] in known:
            passage.update({k: known[passage["id"]][k] for k in ("section_vi", "text_vi")})
    print(f"Bản dịch để tìm kiếm: {len(foreign)} đoạn ({len(missing)} dịch mới)")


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

        add_translations(passages, current["evidence"])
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
            "evidence": [{k: v for k, v in p.items() if k != "lang"} for p in passages],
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
