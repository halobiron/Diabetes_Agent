"""Measured interventions: KB data -> the ones that fit a patient -> the single to-do list."""

import copy

import pytest

from agents.recommender import RecommendationAgent
from tests.test_low_bp_and_prompts import Replies
from tools.measures import has_factor, measures_for
from tools.neo4j_kb import KnowledgeBaseError, rebase_relations, reports_percent, validate_kb

UNKNOWN = {"bmi": 21.0, "weight_kg": 60, "high_bp": 0, "defaulted_fields": []}
ROUTINE = {"escalation": "routine_followup", "alerts": [], "rules": []}


@pytest.fixture(scope="module")
def interventions(knowledge_graph):
    return knowledge_graph.interventions()


def ids(interventions, **patient):
    return [item["id"] for item in measures_for(interventions, {**UNKNOWN, **patient})]


def test_unanswered_is_not_a_bad_habit():
    assert has_factor({"smoker": 1, "defaulted_fields": ["Smoker"]}, "Smoker") is None
    assert has_factor({"smoker": 1}, "Smoker") is True
    assert has_factor({"phys_activity": 1}, "PhysActivity") is False
    assert has_factor({"fruits": 0}, "Fruits") is True
    assert has_factor({"bmi": 23}, "BMI") is True and has_factor({}, "BMI") is None


def test_measures_follow_what_the_person_reported(interventions):
    assert ids(interventions) == []
    assert ids(interventions, smoker=1) == ["smoking_cessation"]
    assert ids(interventions, fruits=1, veggies=0) == ["fruit_veg"]
    assert ids(interventions, high_bp=1) == ["bp_control"]
    # The combined programme is for people who are not already doing one half of it.
    assert ids(interventions, bmi=30) == ["lifestyle_program", "weight_loss"]
    assert ids(interventions, bmi=30, phys_activity=1) == ["weight_loss"]
    assert ids(interventions, phys_activity=0) == ["physical_activity_150"]


def test_measures_are_ordered_by_reduction_and_say_the_kilos(interventions):
    patient = dict(bmi=30, weight_kg=82, high_bp=1, smoker=1, phys_activity=0, fruits=0, veggies=0)
    chosen = measures_for(interventions, patient)
    percents = [item["effect"]["percent"] for item in chosen]
    assert len(chosen) == 6 and percents == sorted(percents, reverse=True)
    assert "7% cân nặng (khoảng 6 kg)" in chosen[0]["action"]


def test_a_reduction_must_be_stated_by_its_passage(knowledge_graph):
    assert reports_percent("reduced by 58 percent", 58)
    assert reports_percent("as much as 30–40%", 30) and reports_percent("as much as 30–40%", 40)
    assert reports_percent("a hazard ratio of 0.75", 25)
    assert not reports_percent("11.0 cases among 58 people", 58)

    kb = copy.deepcopy(knowledge_graph.export_kb())
    rel = next(r for r in kb["relations"] if r["effect"])
    rel["effect"]["percent"] = 99
    with pytest.raises(KnowledgeBaseError, match="99% is not in"):
        validate_kb(kb)


def test_effect_is_dropped_with_the_passage_that_states_it():
    rel = {"from": "a", "type": "REDUCES_RISK_OF", "to": "b", "evidence": ["e1", "e2"]}
    rel["effect"] = {"percent": 10, "evidence_id": "e1"}
    kept, _, _ = rebase_relations([rel], {"e2"})
    assert kept[0]["effect"] is None
    kept, _, _ = rebase_relations([rel], {"e1"})
    assert kept[0]["effect"] == rel["effect"]


def measure(item_id, action, feature, percent):
    effect = {"percent": percent, "percent_max": None, "per": None, "study": "S", "citation": {}}
    return {"id": item_id, "action": action, "factors": [feature], "effect": effect}


MEASURES = [
    measure("smoking_cessation", "Bỏ thuốc lá", "Smoker", 30),
    measure("weight_loss", "Giảm cân", "BMI", 16),
]
SMOKER = {"bmi": 27.0, "smoker": 1, "heavy_alcohol_consump": 1}


def test_llm_explains_each_measure_and_the_list_stays_single():
    agent = RecommendationAgent()
    agent.client = Replies(
        "- weight_loss: Bớt một bát cơm mỗi bữa [1]\n- **smoking_cessation**: Đặt ngày bỏ thuốc\n"
        "- Cai thuốc lá\n- Ngủ đủ giấc\n- Uống đủ nước\n- Khám răng"
    )
    result = agent.recommend(SMOKER, "Low", [], None, ROUTINE, None, MEASURES)
    actions = result["actions"]
    assert [a["id"] for a in actions[:2]] == ["smoking_cessation", "weight_loss"]
    assert actions[0]["detail"] == "Đặt ngày bỏ thuốc"
    assert actions[1]["detail"] == "Bớt một bát cơm mỗi bữa"  # a tip does not borrow a source
    # The KB measure replaces the fixed line about smoking; at most two extra ideas follow.
    assert [a["text"] for a in actions[2:]] == [
        "Giảm rượu bia; hỏi bác sĩ nếu thấy khó tự giảm.",
        "Ngủ đủ giấc",
        "Uống đủ nước",
    ]
    assert "Bỏ thuốc lá (giảm khoảng 30% nguy cơ; S): Đặt ngày bỏ thuốc" in result["text"]


def test_llm_cannot_add_its_own_percentage():
    agent = RecommendationAgent()
    agent.client = Replies("- weight_loss: Giảm cân giúp giảm 90% nguy cơ\n- Ngủ đủ giấc")
    actions = agent.recommend(SMOKER, "Low", [], None, ROUTINE, None, MEASURES)["actions"]
    assert all("90" not in f"{a['text']} {a['detail']}" for a in actions)
    assert actions[1]["id"] == "weight_loss" and actions[1]["effect"]["percent"] == 16


def test_list_without_llm_adds_general_advice_only_when_no_measure_fits():
    agent = RecommendationAgent()
    with_measures = agent.recommend({"bmi": 27.0}, "Low", [], None, ROUTINE, None, MEASURES)
    assert [a["kind"] for a in with_measures["actions"]] == ["measure", "measure"]
    assert [a["kind"] for a in agent.recommend({}, "Low", [])["actions"]] == ["advice"]
