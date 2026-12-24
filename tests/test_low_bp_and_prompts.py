"""Low blood pressure rules and the guarantees around LLM text; no network calls."""

from types import SimpleNamespace

import pytest

from agents.explainer import ExplanationAgent
from agents.llm_context import bullet_lines, driver_summary, plain_symbols
from agents.recommender import RecommendationAgent
from tools.safety import SafetyGuard


def assess(bp):
    return SafetyGuard().assess({"age": 40, "bmi": 25.0, "bp": bp}, "Low")


@pytest.mark.parametrize(
    ("bp", "escalation"),
    [
        (0, "urgent_clinician_review"),
        (69, "urgent_clinician_review"),
        (70, "prompt_clinician_followup"),
        (89, "prompt_clinician_followup"),
        (90, "routine_followup"),
    ],
)
def test_low_blood_pressure_escalates_without_raising_diabetes_risk(bp, escalation):
    safety = assess(bp)
    assert safety["escalation"] == escalation
    assert safety["effective_risk"] == "Low"


class Replies:
    def __init__(self, text):
        self.prompts = []

        def create(**kwargs):
            self.prompts.append(kwargs["messages"][0]["content"])
            message = SimpleNamespace(content=text)
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])

        self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))


PATIENT = {"age": 52, "bmi": 27.0, "bp": 60, "smoker": 1, "heavy_alcohol_consump": 1}
FEATURES = {
    "features": [
        {"feature": "HvyAlcoholConsump", "value": 1, "impact": -0.1, "direction": "lowers risk"},
        {"feature": "GenHlth", "value": 3, "impact": 0.05, "direction": "raises risk"},
        {"feature": "polyuria", "value": 0, "impact": -0.02, "direction": "lowers risk"},
    ]
}


def test_drivers_are_vietnamese_and_never_call_a_harmful_habit_protective():
    text = driver_summary(FEATURES)
    assert "rượu" not in text and "GenHlth" not in text
    assert "sức khỏe tổng quát" in text
    assert "không có triệu chứng đi tiểu nhiều" in text


def test_recommendation_keeps_only_actions_and_adds_the_mandatory_ones():
    agent = RecommendationAgent()
    agent.client = Replies("Chào bạn.\n\n**Việc nên làm:**\n- Đi bộ mỗi ngày [1]\n\nLưu ý: ...")
    safety = assess(60)
    text = agent.recommend(PATIENT, "Low", [], None, safety, FEATURES)["text"]
    lines = text.split("\n")
    assert all(line.startswith("- ") for line in lines)
    assert lines[0].startswith("- Khám bác sĩ khẩn cấp")
    assert "Bỏ thuốc lá" in text and "Giảm rượu bia" in text and "Đi bộ" in text
    assert "Chào bạn" not in text and "Lưu ý" not in text
    assert "urgent_clinician_review" not in agent.client.prompts[0]


def test_recommendation_drops_bullets_that_repeat_a_code_written_action():
    agent = RecommendationAgent()
    agent.client = Replies(
        "- Đo lại huyết áp và gọi 115 nếu choáng\n- Cai thuốc lá\n- Hạn chế bia rượu\n- Đi bộ"
    )
    text = agent.recommend(PATIENT, "Low", [], None, assess(60), FEATURES)["text"]
    lines = text.split("\n")
    assert len(lines) == 4 and lines[-1] == "- Đi bộ"


def test_answer_without_a_list_falls_back_with_urgent_advice_first():
    agent = RecommendationAgent()
    agent.client = Replies("Bạn ổn.")
    text = agent.recommend(PATIENT, "Low", [], None, assess(60), FEATURES)["text"]
    assert text.startswith("- Khám bác sĩ khẩn cấp")
    assert "Bỏ thuốc lá" in text


def test_explanation_states_the_escalation_itself():
    agent = ExplanationAgent()
    agent.client = Replies("Huyết áp $\\ge$ 140.")
    text = agent.explain(PATIENT, 0.05, FEATURES, None, assess(60), "none")
    assert text.startswith("**Khám bác sĩ khẩn cấp:")
    assert "≥ 140" in text


def test_explanation_keeps_short_sentences_together_below_the_warning():
    agent = ExplanationAgent()
    agent.client = Replies("BMI ảnh hưởng đến kết quả.\n\nTuổi cũng góp phần.")
    text = agent.explain(PATIENT, 0.05, FEATURES, None, assess(60), "none")
    warning, reason = text.split("\n\n")
    assert warning.startswith("**Khám bác sĩ khẩn cấp:")
    assert reason == "BMI ảnh hưởng đến kết quả. Tuổi cũng góp phần."


@pytest.mark.parametrize("long_answer", ["Dài. " * 4, "Dài " * 46, None])
def test_overlong_or_unavailable_explanation_uses_supplied_drivers(long_answer):
    agent = ExplanationAgent()
    agent.client = Replies(long_answer) if long_answer else None
    text = agent.explain(PATIENT, 0.05, FEATURES)
    reason = text.split("\n\n")[0]
    assert "Sức khỏe tổng quát" in reason
    assert "Không có triệu chứng đi tiểu nhiều" in reason
    assert "rượu" not in reason and "Dài" not in reason and len(reason.split()) <= 45


def test_helpers():
    assert bullet_lines("- A\r\n  * B\r\n1. C") == ["A", "B", "C"]
    assert plain_symbols("$ \\le $ 5") == "≤ 5"
    with pytest.raises(ValueError):
        bullet_lines("không có danh sách")
