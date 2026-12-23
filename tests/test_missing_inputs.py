"""An unanswered question must not count as the healthy answer."""

from pathlib import Path

import numpy as np
import pytest

from models.risk_model import BACKGROUND_ROWS, RiskModel
from tools.explainability import FeatureExplainer
from tools.what_if import WhatIfSimulator

ROOT = Path(__file__).resolve().parents[1]
MEASURED = {"age": 60, "height_cm": 165, "weight_kg": 80, "bp": 140}
HEALTHY = {
    "high_chol": False,
    "chol_check": True,
    "smoker": False,
    "stroke": False,
    "heart_disease_or_attack": False,
    "phys_activity": True,
    "fruits": True,
    "veggies": True,
    "heavy_alcohol_consump": False,
    "any_healthcare": True,
    "no_doc_bc_cost": False,
    "general_health": 2,
    "mental_health_days": 0,
    "physical_health_days": 0,
    "diff_walk": False,
    "sex": "female",
    "education": 5,
    "income": 7,
}
UNHEALTHY = {
    **HEALTHY,
    "high_chol": True,
    "heart_disease_or_attack": True,
    "phys_activity": False,
    "general_health": 5,
    "physical_health_days": 30,
    "diff_walk": True,
    "income": 2,
}


@pytest.fixture(scope="module")
def model():
    return RiskModel().load_artifact(ROOT / "artifacts/risk_model.joblib")


def test_unanswered_lies_between_the_healthy_and_unhealthy_answers(model):
    blank = model.assess(MEASURED)[0]
    assert (
        model.assess({**MEASURED, **HEALTHY})[0]
        < blank
        < model.assess({**MEASURED, **UNHEALTHY})[0]
    )


def test_estimate_is_the_average_over_people_of_the_same_age(model):
    patient = model.prepare_patient({**MEASURED, **HEALTHY, "high_chol": None})
    row = model.feature_frame(patient)
    assert np.isnan(row["HighChol"].iloc[0]) and row.isna().sum().sum() == 1
    people = model._background_rows(row["Age"].iloc[0])
    assert len(people) == BACKGROUND_ROWS and (people["Age"] - row["Age"].iloc[0]).abs().max() <= 1
    share = people["HighChol"].mean()
    yes, no = (model.assess({**MEASURED, **HEALTHY, "high_chol": v})[0] for v in (True, False))
    assert np.isclose(model.probability(row), share * yes + (1 - share) * no)


def test_same_input_gives_the_same_estimate(model):
    again = RiskModel().load_artifact(ROOT / "artifacts/risk_model.joblib")
    assert model.assess(MEASURED)[0] == model.assess(MEASURED)[0] == again.assess(MEASURED)[0]


def test_complete_answers_are_scored_directly(model):
    patient = model.prepare_patient({**MEASURED, **HEALTHY})
    row = model.feature_frame(patient)
    assert not row.isna().any(axis=None)
    assert model.probability(row) == float(model.model.predict_proba(row)[0][1])


def test_explanations_and_scenarios_work_with_unanswered_inputs(model):
    patient = model.prepare_patient(MEASURED)
    features = FeatureExplainer(model).explain(patient)["features"]
    assert all(np.isfinite([f["value"], f["impact"]]).all() for f in features)
    assert all(f["impact"] == 0 for f in features if f["defaulted"])
    simulator = WhatIfSimulator(model)
    before = simulator.scenarios(patient)["probability_before"]
    assert before == model.assess(MEASURED)[0]
    question = simulator.most_informative_unknown(patient)
    low, high = sorted((question["probability_if_no"], question["probability_if_yes"]))
    assert low < before < high
