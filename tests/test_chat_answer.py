"""The LLM chat answer is shown only when the retrieved passages back it; no network calls."""

from types import SimpleNamespace

import pytest

from agents.chat_answer import NOT_ANSWERED, check_answer, write_answer
from agents.retriever import AI_NOTE, ANSWER_OPENING, NOT_IN_DOCUMENTS, is_dosing_text
from tests.test_llm_client import fake_client
from tests.test_retriever import RetrievalAgent, WordEmbeddings

PASSAGES = [
    {"source_title": "A", "text": "HbA1c từ 6,5% trở lên là đái tháo đường."},
    {"source_title": "B", "text": "Nên vận động 150 phút mỗi tuần."},
]
QUESTION = "Xét nghiệm nào dùng để chẩn đoán đái tháo đường?"


def check(text, question="hỏi"):
    check_answer(text, question, PASSAGES, is_dosing_text)


def test_backed_lines_pass():
    check("- HbA1c từ 6.5% trở lên. [1]\n- Vận động 150 phút mỗi tuần [1, 2].")
    check("Ở tuổi 70 vẫn nên vận động [2].", question="Tôi 70 tuổi")


@pytest.mark.parametrize(
    "text",
    [
        "Nên vận động.",
        "Nên vận động [3].",
        "HbA1c từ 7% [1].",
        "Vận động 150 phút [1].",
        "Uống metformin liều 500 mg [2].",
    ],
)
def test_unbacked_lines_are_rejected(text):
    with pytest.raises(ValueError):
        check(text)


def test_the_model_may_say_the_passages_do_not_answer():
    client = fake_client(NOT_ANSWERED)
    assert write_answer(client, "m", "hỏi", PASSAGES, is_dosing_text) is None


@pytest.fixture
def agent(knowledge_graph):
    return RetrievalAgent(knowledge_graph, WordEmbeddings(), min_relevance=0.1)


def test_chat_shows_the_llm_answer(agent):
    agent.client = fake_client("Có xét nghiệm đường huyết [1].")
    reply = agent.ask(QUESTION)
    assert reply["answer"].startswith("Có xét nghiệm đường huyết [1].")
    assert AI_NOTE in reply["answer"]
    assert reply["trace"]["generation"] == agent.model_name


@pytest.mark.parametrize("content", ["Không có trích dẫn.", None])
def test_chat_quotes_the_passages_when_the_llm_text_is_unusable(agent, content):
    agent.client = fake_client(content)
    reply = agent.ask(QUESTION)
    assert ANSWER_OPENING in reply["answer"] and AI_NOTE not in reply["answer"]
    assert reply["trace"]["generation"] == "extractive"


def test_chat_says_when_the_llm_finds_no_answer(agent):
    agent.client = fake_client(NOT_ANSWERED)
    reply = agent.ask(QUESTION)
    assert NOT_IN_DOCUMENTS in reply["answer"] and reply["status"] == "limited"


def test_dose_questions_never_reach_the_llm(agent):
    def fail(**kwargs):
        raise AssertionError("LLM called")

    agent.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fail)))
    agent.triage = lambda question, vector: "dosing"
    assert agent.ask("Uống metformin bao nhiêu viên?")["citations"] == []
