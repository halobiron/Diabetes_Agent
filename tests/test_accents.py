import pytest

from tools.accents import AccentRestorer, strip_accents

TEXTS = [
    "Đường huyết lúc đói từ 126 mg/dL là đái tháo đường.",
    "Ăn uống lành mạnh giúp kiểm soát đường huyết. Buổi tối nên ăn nhẹ.",
]


@pytest.fixture(scope="module")
def restorer():
    return AccentRestorer(TEXTS)


def test_accents_are_put_back_from_the_surrounding_words(restorer):
    assert restorer.restore("duong huyet luc doi") == "đường huyết lúc đói"
    # "toi" is "tối" in the documents but "tôi" in a chat.
    assert restorer.restore("toi bi dai thao duong, phai lam sao?") == (
        "tôi bị đái tháo đường, phải làm sao?"
    )
    assert restorer.restore("buoi toi nen an gi") == "buổi tối nên ăn gì"


@pytest.mark.parametrize(
    "question",
    [
        "Đường huyết luc doi",  # has accents already
        "what is type 2 diabetes?",
        "HbA1c?",
        "",
    ],
)
def test_other_questions_stay_as_typed(restorer, question):
    assert restorer.restore(question) == question


def test_unknown_words_and_punctuation_survive(restorer):
    assert restorer.restore("duong huyet, pizza 126 mg?") == "đường huyết, pizza 126 mg?"


def test_strip_accents():
    assert strip_accents("Đái tháo đường ở trẻ") == "Dai thao duong o tre"
