import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from agents.llm_context import (
    supplied_inputs,
    symptom_actions,
    unknown_inputs_instruction,
    without_repeats,
)
from api.app import PatientRequest
from memory.profiles import editable_inputs
from models.symptoms import SYMPTOM_FIELDS, SymptomRiskModel, load_symptom_data
from tools.explainability import FeatureExplainer

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def symptom_model():
    return SymptomRiskModel().load_artifact()


def payload():
    return {
        "age": 45,
        "bmi": 27,
        "bp": 130,
        "sex": "female",
        "screening_mode": "symptoms",
        "symptoms": {k: False for k in SYMPTOM_FIELDS},
    }


def test_unknown_symptom_is_not_silently_no():
    data = payload()
    data["symptoms"]["polyuria"] = None
    with pytest.raises(ValidationError):
        PatientRequest.model_validate(data)


@pytest.mark.parametrize("value", ["false", 0, 1])
def test_api_requires_actual_boolean_symptom_answers(value):
    data = payload()
    data["symptoms"]["polyuria"] = value
    with pytest.raises(ValidationError):
        PatientRequest.model_validate(data)


@pytest.mark.parametrize("age", [15, 17, 91])
def test_symptom_model_does_not_extrapolate_age(age):
    with pytest.raises(ValidationError):
        PatientRequest.model_validate({**payload(), "age": age})


def test_sex_is_optional_and_does_not_change_the_symptom_score(symptom_model):
    data = {**payload(), "symptoms": {k: k == "polydipsia" for k in SYMPTOM_FIELDS}}
    scores = {symptom_model.assess({**data, "sex": sex})[0] for sex in ("female", "male", None)}
    assert len(scores) == 1
    assert PatientRequest.model_validate({**data, "sex": None}).sex is None
    _, patient = symptom_model.assess({**data, "sex": None})
    assert "sex" not in patient and "Sex" in patient["unanswered_fields"]


@pytest.mark.parametrize("age", [16, 20, 50, 65, 90])
def test_no_symptoms_is_low_at_every_age(symptom_model, age):
    probability = symptom_model.assess({**payload(), "age": age})[0]
    assert probability < symptom_model.risk_bands["low_max"] / 2


@pytest.mark.parametrize("age", [20, 50, 80])
def test_adding_a_symptom_never_lowers_the_score(symptom_model, age):
    combos = np.array(list(itertools.product((0, 1), repeat=len(SYMPTOM_FIELDS))))
    frame = pd.DataFrame(combos, columns=list(SYMPTOM_FIELDS))
    frame.insert(0, "age", age)
    scores = symptom_model.model.predict_proba(frame[symptom_model.feature_names])[:, 1]
    index = np.arange(len(scores))
    for bit in range(len(SYMPTOM_FIELDS)):
        assert (scores[index | (1 << bit)] >= scores[index] - 1e-9).all()


def test_absent_symptoms_are_not_reported_as_drivers(symptom_model):
    data = {**payload(), "symptoms": {k: k == "polyuria" for k in SYMPTOM_FIELDS}}
    _, patient = symptom_model.assess(data)
    features = {
        f["feature"]: f for f in FeatureExplainer(symptom_model).explain(patient)["features"]
    }
    assert features["polyuria"]["impact"] > 0
    assert all(features[k]["impact"] == 0 for k in SYMPTOM_FIELDS if k != "polyuria")


def test_classic_symptoms_always_lead_to_a_blood_test(symptom_model):
    data = {**payload(), "symptoms": {k: k == "polyuria" for k in SYMPTOM_FIELDS}}
    _, patient = symptom_model.assess(data)
    assert "xét nghiệm đường huyết" in symptom_actions(patient, "Low")[0]
    _, healthy = symptom_model.assess(payload())
    assert symptom_actions(healthy, "Low") == []
    assert symptom_actions(healthy, "Medium")
    assert without_repeats(["Xét nghiệm HbA1c [1].", "Đi bộ mỗi ngày."], patient, None, "Low") == [
        "Đi bộ mỗi ngày."
    ]


def test_symptom_explanation_gives_the_level_not_a_percentage(symptom_model):
    from agents.explainer import ExplanationAgent

    probability, patient = symptom_model.assess(payload())
    agent = ExplanationAgent.__new__(ExplanationAgent)
    agent.client = None
    text = agent.explain(patient, probability, risk="Low")
    assert "mức thấp" in text and "%" not in text.replace("phần trăm", "")


def test_unknown_symptom_keys_are_rejected():
    data = payload()
    data["symptoms"]["typo"] = False
    with pytest.raises(ValidationError):
        PatientRequest.model_validate(data)


def test_legacy_lifestyle_requests_remain_valid_without_symptoms():
    assert (
        PatientRequest.model_validate({"age": 45, "bmi": 27, "bp": 130}).screening_mode
        == "lifestyle"
    )


def test_data_deduplicated_before_split_and_no_profile_overlap(symptom_model):
    X, _, raw_count = load_symptom_data(ROOT / "data/train/symptoms/diabetes_data_upload.csv")
    assert raw_count == 520 and len(X) == 251
    meta = symptom_model.artifact_metadata
    train, val, test = [
        set(meta[k]) for k in ["train_indices", "validation_indices", "test_indices"]
    ]
    assert not train & test and not val & test and not train & val
    assert len(train | val | test) == len(X)
    # Rows that differ only in sex are identical to the model and must share a split.
    profiles = [set(map(tuple, X.iloc[sorted(rows)].to_numpy())) for rows in (train, val, test)]
    assert not profiles[0] & profiles[1] and not profiles[0] & profiles[2]
    assert not profiles[1] & profiles[2]


def test_raw_api_answers_match_training_columns_exactly(symptom_model):
    X, _, _ = load_symptom_data(ROOT / "data/train/symptoms/diabetes_data_upload.csv")
    for index in [0, 17, 70]:
        row = X.iloc[index]
        data = {
            **payload(),
            "age": int(row["age"]),
            "symptoms": {k: bool(row[k]) for k in SYMPTOM_FIELDS},
        }
        probability, prepared = symptom_model.assess(data)
        expected = float(symptom_model.model.predict_proba(X.iloc[[index]])[0, 1])
        assert np.isclose(probability, expected)
        assert prepared["symptoms"] == data["symptoms"]
        assert prepared["defaulted_fields"] == []
        assert "high_chol" not in supplied_inputs(prepared)
        assert "không được suy diễn" in unknown_inputs_instruction(prepared)


def test_roundtrip_keeps_mode_and_all_symptoms(symptom_model):
    data = payload()
    _, patient = symptom_model.assess(data)
    restored = editable_inputs(patient)
    assert restored["screening_mode"] == "symptoms"
    assert restored["symptoms"] == data["symptoms"]


def test_operating_point_matches_the_recorded_metrics(symptom_model):
    metadata = symptom_model.artifact_metadata
    assert metadata["selected_model"] == "monotonic_hist_gradient_boosting"
    assert symptom_model.decision_threshold == 0.5
    assert metadata["test"]["confusion_matrix"] == {
        "true_negative": 9,
        "false_positive": 0,
        "false_negative": 7,
        "true_positive": 34,
    }
    assert metadata["cross_validation"]["roc_auc"]["mean"] > 0.9
    assert "reused holdout" in metadata["test_status"]


def test_sensitivity_explains_integer_inputs_with_fractional_training_medians(symptom_model):
    _, patient = symptom_model.assess(payload())
    explanation = FeatureExplainer(symptom_model).explain(patient)
    assert len(explanation["features"]) == 15
    assert all(np.isfinite(f["impact"]) for f in explanation["features"])


def test_exported_uci_models_reproduce_the_reported_comparison():
    from scripts import verify_symptom_dl as compare

    X, y, _ = load_symptom_data(compare.dl.DATA)
    jobs = compare.fold_jobs(X, y)
    results = json.loads((ROOT / "artifacts/uci_dl_resplits.json").read_text(encoding="utf-8"))
    for name, reported in results["scores"].items():
        scores = compare.score_exported(name, X, y, jobs)
        np.testing.assert_allclose(scores["mean"], reported["mean"], atol=1e-3)
