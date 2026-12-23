import json
import re

import pytest

from agents.retriever import RetrievalAgent
from scripts.evaluate_retrieval import TRIAGE_HELDOUT, triage_quality
from tools.accents import AccentRestorer, strip_accents
from tools.chat_triage import EXAMPLES, REPLIES, ChatTriage, glucose_mgdl
from tools.semantic_embeddings import SemanticEmbeddingModel


@pytest.fixture(scope="module")
def embeddings():
    return SemanticEmbeddingModel()


@pytest.fixture(scope="module")
def triage(embeddings):
    model = ChatTriage(embeddings)
    return lambda question: model(question, embeddings.embed_text(question))


def test_examples_are_labelled_and_separate_from_the_held_out_questions():
    examples = json.loads(EXAMPLES.read_text(encoding="utf-8"))
    heldout = json.loads(TRIAGE_HELDOUT.read_text(encoding="utf-8"))
    assert set(examples) == set(heldout) == {*REPLIES, "normal"} - {"high_glucose"}
    learned = {strip_accents(q).lower().strip(" ?") for group in examples.values() for q in group}
    asked = [strip_accents(q).lower().strip(" ?") for group in heldout.values() for q in group]
    assert not learned & set(asked)


def test_no_danger_is_missed_on_questions_the_model_never_saw(triage):
    quality = triage_quality(triage)
    assert quality["danger_missed"] == []
    assert len(quality["dose_missed"]) <= 1
    assert len(quality["false_alarms"]) <= 2


@pytest.mark.parametrize(
    "question,mgdl",
    [
        ("Đường huyết của tôi 25 mmol/L phải làm sao", 450),
        ("duong huyet 25 co sao khong", 450),
        ("Đường huyết đo được 450 mg/dL có nguy hiểm không?", 450),
        ("đường huyết lúc đói 18,5", 333),
        ("sáng nay đường tụt còn 2.9", 52.2),
        ("đường huyết 50 mg/dL", 50),
        ("Đường huyết của người 60 tuổi nên là bao nhiêu", None),
        ("chỉ số đường huyết GI 55 là thấp?", None),
        ("HbA1c 6,5% là gì?", None),
    ],
)
def test_glucose_values_are_read_with_their_unit(question, mgdl):
    assert glucose_mgdl(question) == (None if mgdl is None else pytest.approx(mgdl))


@pytest.mark.parametrize(
    "question,code",
    [
        ("Đường huyết đo được 450 mg/dL có nguy hiểm không?", "high_glucose"),
        ("Đường huyết 2,8 mmol/L thì làm gì", "low_glucose"),
        ("Đường huyết 126 mg/dL có phải tiểu đường không?", None),
    ],
)
def test_a_dangerous_glucose_value_is_recognised(triage, question, code):
    assert triage(question) == code


def test_replies_never_contain_a_dose():
    for reply in REPLIES.values():
        assert not re.search(r"\d+\s*(?:mg(?!/dL)|đơn vị|đv|units?|viên)", reply)


@pytest.mark.parametrize("code,status", [("self_harm", "urgent"), ("dosing", "none")])
def test_ask_gives_the_fixed_reply_without_passages(code, status):
    class OneVector:
        name = "none"

        def embed_text(self, _text):
            return [1.0]

    agent = RetrievalAgent.__new__(RetrievalAgent)
    agent.embedding_model, agent.accents = OneVector(), AccentRestorer([])
    agent.kb_source, agent.ids, agent.withheld = "test", ["e1"], set()
    agent.ask_min_relevance, agent.factor_patterns = 0.5, {}
    agent.triage = lambda question, vector: code
    reply = agent.ask("câu hỏi")
    assert reply["answer"] == REPLIES[code]
    assert reply["status"] == status and reply["citations"] == []
    assert reply["trace"]["triage"] == code
