"""Export cached corpus sources to individual PDFs and one combined PDF.

Install: python -m pip install -r scripts/requirements-pdf.txt
Run: python scripts/export_corpus_pdf.py
No network access or Neo4j connection is required.
"""

import argparse
import html
import json
import os
from pathlib import Path
import shutil

import pymupdf

from collect_corpus import web_blocks


ROOT = Path(__file__).resolve().parent.parent


def render_source(source, cache, target, fonts):
    blocks = web_blocks(cache.read_text(encoding="utf-8"), source.get("selector"))
    if not blocks:
        raise ValueError(f"No article content in {cache}")
    esc = html.escape
    body = [
        f"<h1>{esc(source['title'])}</h1>",
        f"<p class='meta'>{esc(source['publisher'])}</p>",
        f"<p class='meta'>URL: {esc(source['url'])}</p>",
        "<p class='meta'>Bản xuất từ nội dung web đã lưu trong dự án.</p><hr>",
    ]
    for kind, text in blocks:
        tag = "h2" if kind == "h" else "p"
        body.append(f"<{tag}>{esc(text)}</{tag}>")
    css = """
        @font-face { font-family: Article; src: url(arial.ttf); }
        @font-face { font-family: Article; src: url(arialbd.ttf); font-weight: bold; }
        body { font-family: Article; font-size: 10.5pt; line-height: 1.5; color: #202c39; }
        h1 { font-size: 20pt; color: #164c63; margin-bottom: 12pt; }
        h2 { font-size: 13pt; color: #164c63; margin-top: 16pt; }
        p { margin: 0 0 8pt; }
        .meta { font-size: 9pt; color: #52606d; }
    """
    story = pymupdf.Story("".join(body), user_css=css, archive=pymupdf.Archive(str(fonts)))
    page = pymupdf.paper_rect("a4")

    def rectangle(_number, _filled):
        return page, page + (48, 45, -48, -48), None

    with pymupdf.DocumentWriter(str(target)) as writer:
        story.write(writer, rectangle)
    with pymupdf.open(target) as document:
        document.set_metadata({"title": source["title"], "author": source["publisher"],
                               "subject": source["url"]})
        for number, pdf_page in enumerate(document, 1):
            pdf_page.insert_text((48, page.height - 25), f"{source['id']} | {number}",
                                 fontsize=8, color=(0.35, 0.4, 0.45))
        document.saveIncr()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/corpus/pdf")
    parser.add_argument("--fonts", type=Path,
                        default=Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts")
    args = parser.parse_args()
    corpus = ROOT / "data/corpus"
    sources = json.loads((corpus / "sources.json").read_text(encoding="utf-8"))["sources"]
    # Validate all inputs before producing any output.
    for source in sources:
        suffix = "pdf" if source["type"] == "pdf" else "html"
        path = corpus / ".cache" / f"{source['id']}.{suffix}"
        if not path.is_file() or not path.stat().st_size:
            raise FileNotFoundError(f"Missing cached source: {path}")
    for filename in ("arial.ttf", "arialbd.ttf"):
        if not (args.fonts / filename).is_file():
            raise FileNotFoundError(f"Missing Unicode font: {args.fonts / filename}")
    args.output.mkdir(parents=True, exist_ok=True)
    index = []
    combined = pymupdf.open()
    toc = []
    for source in sources:
        target = args.output / f"{source['id']}.pdf"
        if source["type"] == "pdf":
            shutil.copy2(corpus / ".cache" / target.name, target)
        else:
            render_source(source, corpus / ".cache" / f"{source['id']}.html", target, args.fonts)
        with pymupdf.open(target) as document:
            first_page = len(combined) + 1
            toc.append([1, source["title"], first_page])
            combined.insert_pdf(document)
            index.append({**source, "file": target.name, "pages": len(document),
                          "combined_start_page": first_page})
        print(f"{target.name}: {index[-1]['pages']} pages")
    combined.set_toc(toc)
    combined.set_metadata({"title": "Tài liệu nguồn web - Healthcare Agent System"})
    combined.save(args.output / "tong_hop_tai_lieu_web.pdf", deflate=True)
    print(f"Combined: {len(combined)} pages")
    combined.close()
    (args.output / "index.json").write_text(
        json.dumps({"sources": index}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
