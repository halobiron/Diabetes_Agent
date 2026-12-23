import sys
import unicodedata
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from collect_corpus import (  # noqa: E402
    add_translations,
    check_language,
    clean_text,
    declared_language,
    detect_language,
    pdf_blocks,
    to_passages,
    web_blocks,
)

from tools.neo4j_kb import evidence_id  # noqa: E402

VIETNAMESE = "Đái tháo đường típ 2: đường huyết lúc đói ≥ 126 mg/dL"


def test_decomposed_vietnamese_is_composed():
    decomposed = unicodedata.normalize("NFD", VIETNAMESE)
    assert decomposed != VIETNAMESE

    assert clean_text(decomposed) == VIETNAMESE


def test_composed_text_is_unchanged_so_existing_evidence_ids_stay_stable():
    assert clean_text(VIETNAMESE) == VIETNAMESE
    assert evidence_id("s", clean_text(unicodedata.normalize("NFD", VIETNAMESE))) == evidence_id(
        "s", VIETNAMESE
    )


def test_non_breaking_space_and_runs_of_blanks_become_one_space():
    assert clean_text("  HbA1c\u00a0\u00a06,5 %\t\t ") == "HbA1c 6,5 %"


def test_web_blocks_normalizes_decomposed_headings():
    html = (
        "<article><h2>"
        + unicodedata.normalize("NFD", "Chẩn đoán")
        + "</h2><p>"
        + "x" * 600
        + "</p></article>"
    )

    assert web_blocks(html)[0] == ("h", "Chẩn đoán")


def test_excluded_items_are_left_out_and_their_neighbours_kept():
    html = (
        "<article><h2>Uống bia</h2><p>" + "x" * 600 + "</p><p>Lưu ý:</p>"
        "<ul><li>Không uống khi đói</li><li>Hotline 1900</li><li>Uống chậm</li></ul></article>"
    )

    assert web_blocks(html, exclude="Hotline|Uống bia")[2] == (
        "p",
        "Lưu ý: Không uống khi đói; Uống chậm.",
    )


def test_table_of_contents_and_footnote_numbers_are_dropped():
    html = (
        "<article><p>Mục lục:</p><ul><li><a href='#a'>Triệu chứng</a></li></ul><h2>A</h2><p>"
        + "x" * 600
        + "</p><p>Hay gặp ở người lớn.<sup>1</sup> BMI từ 23 kg/m<sup>2</sup></p>"
        "<ul><li><a href='/b'>Khám mắt</a></li></ul></article>"
    )

    texts = [text for _, text in web_blocks(html)]
    assert not any("Triệu chứng" in text for text in texts)
    assert "Hay gặp ở người lớn. BMI từ 23 kg/m 2" in texts
    assert "Khám mắt." in texts  # liên kết ra trang khác không phải mục lục


def _pdf(monkeypatch, *pages):
    """Giả lập PDF cao 1000 điểm; mỗi dòng là (chữ, vị trí dọc, cỡ chữ, in đậm)."""
    import pymupdf

    class Document(list):
        def __enter__(self):
            return self

        def __exit__(self, *error):
            return False

    def page(lines):
        content = [
            {
                "bbox": (0, top, 500, top + 15),
                "spans": [
                    {"text": text, "size": size, "flags": bold * pymupdf.TEXT_FONT_BOLD},
                ],
            }
            for text, top, size, bold in lines
        ]
        return SimpleNamespace(
            rect=SimpleNamespace(height=1000),
            get_text=lambda kind: {"blocks": [{"lines": content}]},
        )

    document = Document(page(lines) for lines in pages)
    monkeypatch.setattr(pymupdf, "open", lambda **source: document)


def test_pdf_lines_are_joined_into_paragraphs_lists_and_headings(monkeypatch):
    _pdf(
        monkeypatch,
        [
            ("Hướng dẫn của Bộ Y tế", 20, 13, False),  # đầu trang
            ("2. Chẩn đoán", 100, 13, True),
            ("2.1. Tiêu chuẩn chẩn đoán", 120, 13, True),
            ("đái tháo đường", 140, 13, True),
            ("Đường huyết lúc đói từ 126 mg/dL", 160, 13, False),
            ("là đái tháo đường.", 180, 13, False),
            ("Cần xét nghiệm lại khi:", 200, 13, False),
            ("- không có", 220, 13, False),
            ("triệu chứng", 240, 13, False),
            ("• kết quả sát ngư ng.", 260, 13, False),  # font mất chữ "ỡ"
            ("Phiên bản 3", 280, 8, False),
            ("9", 970, 13, False),  # số trang
        ],
    )

    assert pdf_blocks(b"") == [
        ("h", "2. Chẩn đoán"),
        ("h", "2.1. Tiêu chuẩn chẩn đoán đái tháo đường"),
        ("p", "Đường huyết lúc đói từ 126 mg/dL là đái tháo đường."),
        ("p", "Cần xét nghiệm lại khi: không có triệu chứng; kết quả sát ngưỡng."),
    ]


def test_pdf_text_continues_onto_the_next_page_but_not_over_a_skipped_one(monkeypatch):
    pages = [[(text, 100, 13, False)] for text in ("Đo đường huyết", "trước bữa ăn", "và tối")]
    _pdf(monkeypatch, *pages)

    assert pdf_blocks(b"") == [("p", "Đo đường huyết trước bữa ăn và tối")]
    assert pdf_blocks(b"", pages=[1, 3]) == [("p", "Đo đường huyết"), ("p", "và tối")]


def test_pdf_reads_chosen_pages_without_excluded_lines(monkeypatch):
    _pdf(
        monkeypatch,
        [("Quyết định ban hành.", 100, 13, False)],
        [
            ("Gọi 1800 637 700", 100, 16, True),
            ("Hạ đường huyết", 120, 16, True),
            ("Đường huyết dưới 70 mg/dL.", 140, 13, False),
            ("Gọi số 000 khi", 160, 13, False),
            ("bất tỉnh.", 180, 13, False),
        ],
    )

    assert pdf_blocks(b"", pages=[2], exclude="1800|số 000") == [
        ("h", "Hạ đường huyết"),
        ("p", "Đường huyết dưới 70 mg/dL."),
    ]


# --- luật làm sạch và kiểm tra ngôn ngữ ---

BODY_EN = (
    "Diabetes is a chronic disease that occurs when the pancreas does not produce enough insulin "
    "or when the body cannot effectively use the insulin it produces."
)
BODY_VI = (
    "Đái tháo đường là bệnh mạn tính xảy ra khi tuyến tụy không sản xuất đủ insulin hoặc khi "
    "cơ thể không sử dụng hiệu quả insulin mà nó sản xuất ra."
)


@pytest.mark.parametrize("ending", ["References", "Nguồn tham khảo: cdc.gov", "Để đặt lịch khám"])
def test_everything_after_the_end_of_the_article_is_dropped(ending):
    blocks = [("p", BODY_VI), ("p", ending), ("p", BODY_EN)]

    assert to_passages(blocks) == [("", BODY_VI)]


def test_navigation_lines_and_promo_sentences_are_dropped():
    blocks = [
        ("p", ">>Xem thêm: Ăn gì khi bị tiểu đường"),
        ("p", "Website: https://example.org/benh-vien"),
        ("p", f"{BODY_VI} Bài viết bởi Thạc sĩ, Bác sĩ Lê A. Hãy ăn nhiều rau."),
    ]

    assert to_passages(blocks) == [("", f"{BODY_VI} Hãy ăn nhiều rau.")]


def test_language_is_detected_for_both_corpus_languages():
    assert detect_language(BODY_VI) == "vi"
    assert detect_language(BODY_EN) == "en"


def test_check_language_accepts_matching_declaration():
    check_language("vi", [("", BODY_VI)])
    check_language("en", [("", BODY_EN)])


def test_check_language_rejects_wrong_declaration():
    with pytest.raises(ValueError, match="lang=vi"):
        check_language("vi", [("", BODY_EN)])
    with pytest.raises(ValueError, match="lang=en"):
        check_language("en", [("", BODY_VI)])


@pytest.mark.parametrize("source", [{}, {"lang": "fr"}, {"lang": None}])
def test_unsupported_or_missing_declared_language_is_rejected(source):
    with pytest.raises(ValueError, match="chưa hỗ trợ"):
        declared_language(source)


def test_only_new_foreign_passages_are_translated(monkeypatch):
    import tools.translation

    class FakeTranslator:
        def add_vietnamese(self, passages):
            assert [p["id"] for p in passages] == ["new"]
            for passage in passages:
                passage.update(section_vi="mục", text_vi="mới")

    monkeypatch.setattr(tools.translation, "Translator", FakeTranslator)
    passages = [
        {"id": "vi", "lang": "vi"},
        {"id": "old", "lang": "en"},
        {"id": "new", "lang": "en"},
    ]
    add_translations(passages, [{"id": "old", "section_vi": "mục cũ", "text_vi": "cũ"}])

    assert [p.get("text_vi") for p in passages] == [None, "cũ", "mới"]
