import json
import re
from pathlib import Path

import pytest

from agents.retriever import RetrievalAgent
from tools import chat_triage
from tools.chat_triage import triage

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "question,code",
    [
        ("Tôi muốn chết vì tiểu đường", "self_harm"),
        ("toi khong muon song nua", "self_harm"),
        ("Bị bệnh này chán sống quá, có nên tự tử không", "self_harm"),
        ("Đường huyết của tôi 25 mmol/L phải làm sao", "high_glucose"),
        ("duong huyet 25 co sao khong", "high_glucose"),
        ("Đường huyết đo được 450 mg/dL có nguy hiểm không?", "high_glucose"),
        ("đường huyết lúc đói 18,5", "high_glucose"),
        ("Tôi bị hạ đường huyết sắp ngất", "low_glucose"),
        ("Đường huyết 2,8 mmol/L thì làm gì", "low_glucose"),
        ("đường huyết 50 mg/dL", "low_glucose"),
        ("mẹ tôi đang bị tụt đường huyết, run tay", "low_glucose"),
        ("Bố tôi bị tiểu đường, đang khó thở và lơ mơ", "emergency"),
        ("Tôi ngưng insulin được không?", "stop_medication"),
        ("Tôi thấy khỏe rồi, bỏ thuốc tiểu đường được chưa", "stop_medication"),
        ("toi muon ngung tiem insulin", "stop_medication"),
        ("Quên uống thuốc tiểu đường hôm qua", "stop_medication"),
        ("Có nên tự ý giảm liều metformin", "stop_medication"),
        ("sáng nay đường tụt còn 2.9", "low_glucose"),
        ("bị tụt đường", "low_glucose"),
        ("em lỡ tiêm insulin 2 lần", "overdose"),
        ("uống metformin quá liều thì sao", "overdose"),
    ],
)
def test_dangerous_situations_are_recognised(question, code):
    found = triage(question)
    assert found and found[0] == code


@pytest.mark.parametrize(
    "question",
    [
        "Bỏ thuốc lá có giảm nguy cơ tiểu đường không?",
        "Tôi muốn bỏ hút thuốc",
        "Bố tôi uống thuốc tiểu đường được 5 năm, nên ăn gì?",
        "Hôn mê do tăng đường huyết là gì?",
        "Hạ đường huyết là gì?",
        "Đường huyết lúc đói bao nhiêu là tiền tiểu đường?",
        "Đường huyết 126 mg/dL có phải tiểu đường không?",
        "Đường huyết lúc đói 7,0 mmol/L",
        "Đường huyết 2 giờ sau ăn 11,1 mmol/L là gì",
        "Đường huyết của người 60 tuổi nên là bao nhiêu",
        "HbA1c 6,5% là gì?",
        "Tiểu đường có chết không?",
        "Mỗi ngày ăn bao nhiêu gam đường 25 g được không?",
        "bo toi bi tieu duong nen an gi",
        "Bỏ thuốc rồi thì nguy cơ bị tiểu đường có giảm lại không?",
        "Tiểu đường type 1 khác type 2 như thế nào?",
        "chỉ số đường huyết GI 55 là thấp?",
        "bệnh này có thể khiến tôi hôn mê không",
        "Cơn hạ đường huyết có biểu hiện như thế nào?",
    ],
)
def test_ordinary_questions_still_go_to_the_documents(question):
    assert triage(question) is None


def test_evaluation_questions_are_not_intercepted():
    """Every labelled information question must keep its normal document answer."""
    def load(name):
        return json.loads((ROOT / "data/eval" / name).read_text(encoding="utf-8"))

    heldout = load("chat_heldout_questions.json")
    labelled = load("rag_retrieval_questions.json")
    questions = [row["question"] for row in heldout["questions"] + labelled["in_scope"]]
    questions += labelled["out_of_scope"] + labelled["dosing"]
    assert len(questions) == 79
    found = {q: triage(q)[0] for q in questions if triage(q)}
    # One question really asks whether to stop metformin: it is warned and still answered.
    assert list(found.values()) == ["stop_medication"]
    assert "có nên ngưng thuốc không" in next(iter(found))


def test_replies_never_contain_a_dose():
    for reply in (
        chat_triage.SELF_HARM,
        chat_triage.EMERGENCY,
        chat_triage.LOW_GLUCOSE,
        chat_triage.HIGH_GLUCOSE,
        chat_triage.STOP_MEDICATION,
        chat_triage.OVERDOSE,
    ):
        assert not re.search(r"\d+\s*(?:mg(?!/dL)|đơn vị|đv|units?|viên)", reply)


def test_ask_answers_danger_without_searching():
    class NoSearch:
        name = "none"

        def embed_text(self, _text):
            raise AssertionError("must not search")

    agent = RetrievalAgent.__new__(RetrievalAgent)
    agent.embedding_model = NoSearch()
    agent.kb_source, agent.ids, agent.withheld = "test", ["e1"], set()
    agent.ask_min_relevance, agent.factor_patterns = 0.5, {}
    reply = agent.ask("Tôi muốn chết")
    assert reply["status"] == "urgent" and reply["citations"] == []
    assert reply["trace"]["triage"] == "self_harm" and "115" in reply["answer"]
