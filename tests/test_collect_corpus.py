import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from collect_corpus import clean_text, web_blocks  # noqa: E402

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


def test_pdf_ligatures_and_invisible_characters_are_removed():
    assert clean_text("di\u00adabetes \ufb01nd \ufb02uid") == "diabetes find fluid"
    assert clean_text("a\u200bb\ufeffc") == "abc"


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


# --- luật làm sạch và kiểm tra ngôn ngữ ---

import pytest  # noqa: E402
from collect_corpus import (  # noqa: E402
    RULES,
    check_language,
    declared_language,
    detect_language,
    to_passages,
)

from tools.neo4j_kb import SOURCE_LANGUAGES  # noqa: E402

BODY_EN = (
    "Diabetes is a chronic disease that occurs when the pancreas does not produce enough insulin "
    "or when the body cannot effectively use the insulin it produces."
)
BODY_VI = (
    "Đái tháo đường là bệnh mạn tính xảy ra khi tuyến tụy không sản xuất đủ insulin hoặc khi "
    "cơ thể không sử dụng hiệu quả insulin mà nó sản xuất ra."
)


def test_every_source_language_has_cleaning_rules():
    assert set(RULES) == SOURCE_LANGUAGES


def test_english_references_end_the_article():
    blocks = [("p", BODY_EN), ("p", "References"), ("p", BODY_EN + " (a reference entry)")]

    texts = [text for _, text in to_passages(blocks, "en")]

    assert texts == [BODY_EN]


def test_english_boilerplate_lines_and_promo_sentences_are_dropped():
    blocks = [
        ("p", "Subscribe to our newsletter"),
        ("p", "© 2026 Example Health. All rights reserved."),
        ("p", f"{BODY_EN} Written by Jane Doe, MD. Eat well."),
    ]

    passages = to_passages(blocks, "en")

    assert len(passages) == 1
    assert "newsletter" not in passages[0][1] and "Written by" not in passages[0][1]
    assert "Eat well." in passages[0][1]


def test_clinical_advice_with_review_wording_is_kept():
    advice = "Your results should be reviewed by a doctor. Medically reviewed by Jane Doe."
    blocks = [("p", f"{BODY_EN} {advice}")]

    text = to_passages(blocks, "en")[0][1]

    assert "reviewed by a doctor" in text
    assert "Jane Doe" not in text


def test_vietnamese_rules_do_not_filter_english_sources():
    # Trước đây luật tiếng Việt áp cho mọi nguồn; nay mỗi ngôn ngữ dùng bộ luật riêng.
    text = f"{BODY_EN} Hotline 1900 for more information about the clinic."

    assert "Hotline" in to_passages([("p", text)], "en")[0][1]


def test_vietnamese_rules_still_drop_vietnamese_promo():
    blocks = [("p", "Đặt lịch khám ngay hôm nay"), ("p", BODY_VI)]

    assert [text for _, text in to_passages(blocks, "vi")] == [BODY_VI]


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
