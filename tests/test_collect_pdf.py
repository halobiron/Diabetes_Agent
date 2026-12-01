import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import collect_corpus as cc  # noqa: E402
from collect_corpus import RULES, join_wrapped, pdf_article_blocks, process, repeated_edge_lines  # noqa: E402

BODY = 10.5
HEAD = 13.0
FULL = "Đái tháo đường là bệnh mạn tính cần được theo dõi đường huyết thường xuyên và đều đặn"


def line(text, size=BODY):
    return (text, size)


def test_headings_footers_and_small_print_are_separated_from_body_text():
    page = [
        line("Tầm soát đái tháo đường", 20.0),
        line("Vinmec", 9.0),
        line("URL: https://example.org/x", 9.0),
        line("1. Đối tượng cần tầm soát", HEAD),
        line(FULL),
        line(FULL),
        line("Người trên 45 tuổi nên tầm soát."),
        line("nguon | 1", 8.0),
    ]

    assert pdf_article_blocks([page]) == [
        ("h", "Tầm soát đái tháo đường"),
        ("h", "1. Đối tượng cần tầm soát"),
        ("p", f"{FULL} {FULL} Người trên 45 tuổi nên tầm soát."),
    ]


def test_wrapped_heading_lines_become_one_heading():
    page = [line("Tầm soát đái tháo", 20.0), line("đường là gì?", 20.0), line(FULL)]

    assert pdf_article_blocks([page])[0] == ("h", "Tầm soát đái tháo đường là gì?")


def test_short_sentence_ends_a_paragraph_but_a_full_line_does_not():
    page = [line(FULL), line("Câu ngắn."), line(FULL), line(FULL)]

    blocks = pdf_article_blocks([page])

    assert blocks == [("p", f"{FULL} Câu ngắn."), ("p", f"{FULL} {FULL}")]


def test_repeated_footer_is_removed_only_at_page_edges():
    middle = [line(FULL)] * 4

    def page(number):
        return (
            [line(FULL)] * 2
            + [line("income countries.")]
            + middle
            + [line(FULL), line(f"src | {number}")]
        )

    dropped = repeated_edge_lines([page(1), page(2), page(3)])

    footer = len(page(1)) - 1
    assert all(footer in d for d in dropped)
    assert all(2 not in d for d in dropped)  # same sentence mid-page is body text


def test_single_page_has_no_repeated_lines():
    assert repeated_edge_lines([[line("a"), line("b")]]) == [set()]


def test_advert_line_without_final_period_does_not_swallow_the_next_paragraph():
    byline = "Bài viết được tư vấn chuyên môn bởi ThS.BS Nguyễn Văn A"
    page = [line(byline), line(FULL), line("Đái tháo đường cần theo dõi lâu dài.")]
    page += [line(FULL)] * 8  # độ dài dòng đầy được ước lượng từ cả tài liệu

    blocks = pdf_article_blocks([page], RULES["vi"])

    assert blocks[0] == ("p", byline)
    assert blocks[1][1].startswith(FULL)
    passages = cc.to_passages([("h", "Mục")] + blocks, "vi")
    assert "Đái tháo đường cần theo dõi lâu dài." in passages[0][1]
    assert "tư vấn chuyên môn" not in passages[0][1]


def test_closing_call_to_action_is_not_glued_to_the_last_paragraph():
    page = [
        line(FULL),
        line("Câu cuối của bài."),
        line("Để đặt lịch khám tại viện, Quý khách vui lòng gọi"),
    ]

    blocks = pdf_article_blocks([page], RULES["vi"])

    assert [text for _, text in cc.to_passages(blocks, "vi")] == [f"{FULL} Câu cuối của bài."]


def test_hyphen_at_line_wrap_joins_compound_words():
    assert join_wrapped(["in low- and middle-", "income countries"]) == (
        "in low- and middle-income countries"
    )
    assert join_wrapped(["Đái tháo", "đường"]) == "Đái tháo đường"
    assert join_wrapped(["đoạn 1 -", "Mục"]) == "đoạn 1 - Mục"  # not a word hyphen


def test_unknown_layout_is_rejected():
    with pytest.raises(ValueError, match="pdf_layout"):
        cc.pdf_blocks(b"", "grid")


# --- PDF thật, tạo bằng PyMuPDF (phụ thuộc tùy chọn của export_corpus_pdf.py) ---


BODY_EN = [
    "Diabetes is a chronic disease that occurs when the pancreas does not make enough insulin.",
    "A fasting blood glucose of 126 mg/dL or higher means you should see a doctor.",
    "People who are overweight or have a family history of diabetes should be screened early.",
    "Healthy eating and regular physical activity help to prevent type 2 diabetes in adults.",
]


@pytest.fixture
def article_pdf(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    document = pymupdf.open()
    for number in (1, 2):
        page = document.new_page()
        page.insert_text(
            (50, 60), "Diabetes screening" if number == 1 else "Section two", fontsize=20
        )
        for row, sentence in enumerate(BODY_EN):
            page.insert_text((50, 100 + 14 * row), sentence, fontsize=10.5)
        page.insert_text((50, 800), f"nguon | {number}", fontsize=8)
    path = tmp_path / "pdf" / "nguon.pdf"
    path.parent.mkdir()
    document.save(path)
    return path


def test_real_pdf_gives_headings_body_and_no_footer(article_pdf):
    blocks = cc.pdf_blocks(article_pdf.read_bytes(), "article", RULES["en"])

    assert ("h", "Diabetes screening") in blocks and ("h", "Section two") in blocks
    assert all("nguon |" not in text for _, text in blocks)
    assert any("126 mg/dL" in text for kind, text in blocks if kind == "p")


def test_source_with_pdf_file_is_read_from_the_local_pdf(article_pdf, monkeypatch):
    monkeypatch.setattr(cc, "ROOT", article_pdf.parent.parent)
    source = {
        "id": "nguon",
        "title": "T",
        "type": "web",
        "lang": "en",
        "url": "https://example.org/never-fetched",
        "pdf_file": "pdf/nguon.pdf",
        "pdf_layout": "article",
    }
    monkeypatch.setattr(cc, "fetch", lambda *a, **k: pytest.fail("không được tải URL"))

    evidence = process(source)

    assert evidence and {e["lang"] for e in evidence} == {"en"}
    assert {e["section"] for e in evidence} <= {"Diabetes screening", "Section two"}


def test_missing_local_pdf_names_the_export_script(tmp_path, monkeypatch):
    monkeypatch.setattr(cc, "ROOT", tmp_path)
    source = {
        "id": "x",
        "title": "T",
        "type": "web",
        "lang": "vi",
        "url": "u",
        "pdf_file": "no.pdf",
    }

    with pytest.raises(FileNotFoundError, match="export_corpus_pdf.py"):
        process(source)
