"""The NHANES adjustment and the family history answer inside the application."""

import json
from pathlib import Path

import pytest

from memory.profiles import editable_inputs
from memory.store import MemoryAgent
from models.risk_model import RiskModel
from tools.explainability import FeatureExplainer
from tools.patient_guidance import build_followup
from tools.what_if import WhatIfSimulator

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"
MODEL = ARTIFACTS / "risk_model.joblib"
ADJUSTMENT = ARTIFACTS / "nhanes_adjustment.json"
PATIENT = {"age": 45, "height_cm": 165, "weight_kg": 72, "bp": 135}


@pytest.fixture(scope="module")
def adjusted():
    return RiskModel().load_artifact(MODEL).load_adjustment(ADJUSTMENT)


def test_an_adjustment_of_another_model_stops_the_start(tmp_path):
    path = tmp_path / "adjustment.json"
    other = {**json.loads(ADJUSTMENT.read_text("utf-8")), "base_model_version": "another-model"}
    path.write_text(json.dumps(other), "utf-8")
    with pytest.raises(ValueError, match="another-model"):
        RiskModel().load_artifact(MODEL).load_adjustment(path)


def test_version_and_thresholds_belong_to_the_adjusted_model(adjusted):
    original = RiskModel().load_artifact(MODEL)
    bands = json.loads(ADJUSTMENT.read_text("utf-8"))["risk_bands"]
    assert adjusted.risk_bands == bands != original.risk_bands
    assert adjusted.decision_threshold == bands["low_max"]
    assert adjusted.model_version != original.model_version


def test_blank_lies_between_no_and_yes(adjusted):
    no, blank, yes = (
        adjusted.assess({**PATIENT, "family_history": answer})[0] for answer in (False, None, True)
    )
    assert no < blank < yes


def test_blank_is_reported_as_unanswered(adjusted):
    patient = adjusted.prepare_patient(PATIENT)
    assert "FamilyHistory" in patient["defaulted_fields"]
    assert editable_inputs(patient)["family_history"] is None
    answered = adjusted.prepare_patient({**PATIENT, "family_history": True})
    assert "FamilyHistory" not in answered["defaulted_fields"]
    assert editable_inputs(answered)["family_history"] is True


def test_explained_as_a_driver_but_never_as_something_to_change(adjusted):
    def impact(patient):
        features = FeatureExplainer(adjusted).explain(patient)["features"]
        return next(f["impact"] for f in features if f["feature"] == "FamilyHistory")

    yes = adjusted.prepare_patient({**PATIENT, "family_history": True})
    assert impact(yes) > 0
    assert impact(adjusted.prepare_patient(PATIENT)) == 0
    keys = {entry["key"] for entry in WhatIfSimulator(adjusted).scenarios(yes)["scenarios"]}
    assert keys <= {"weight_loss", "physical_activity", "smoking_cessation", "blood_pressure"}


def test_question_is_asked_until_answered_or_skipped(adjusted):
    simulator = WhatIfSimulator(adjusted)
    unknown = simulator.most_informative_unknown(adjusted.prepare_patient(PATIENT))
    assert unknown["field"] == "family_history"
    assert "anh chị em ruột" in build_followup(unknown)["question"]
    for extra in ({"family_history": False}, {"skipped_fields": ["family_history"]}):
        following = simulator.most_informative_unknown(
            adjusted.prepare_patient({**PATIENT, **extra})
        )
        assert following is None or following["field"] != "family_history"


def test_history_shows_a_changed_answer_without_judging_it():
    changes = MemoryAgent._diff(MemoryAgent, {"family_history": False}, {"family_history": True})
    assert [(c["previous"], c["current"], c["direction"]) for c in changes] == [
        ("Không", "Có", "neutral")
    ]
