"""Exercise selection and artifact persistence without expensive GPU training."""

import json

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.model_selection import train_test_split
from sklearn.utils.validation import check_is_fitted

from models import training_pipeline as training
from models.risk_model import RiskModel
from models.screening import ProbabilityEnsemble


class ColumnProbabilityClassifier(ClassifierMixin, BaseEstimator):
    """Predict controlled probabilities with complementary errors in each member."""

    def __init__(self, column):
        self.column = column

    def fit(self, X, y, sample_weight=None):
        self.classes_ = np.array([0, 1])
        self.fit_indices_ = list(X.index)
        return self

    def predict_proba(self, X):
        check_is_fitted(self, "classes_")
        probabilities = X[self.column].to_numpy()
        return np.column_stack([1 - probabilities, probabilities])


@pytest.fixture
def training_case(monkeypatch):
    rng = np.random.default_rng(42)
    y = pd.Series(rng.integers(0, 2, 600))
    errors = rng.integers(0, 4, len(y))
    X = pd.DataFrame(0.0, index=y.index, columns=training.FEATURE_NAMES)
    for column, error_group in [("HighBP", 0), ("HighChol", 1)]:
        X[column] = np.where(y == 1, 0.95, 0.05)
        X.loc[errors == error_group, column] = np.where(y[errors == error_group] == 1, 0.45, 0.55)
    models = {
        "mlp": ColumnProbabilityClassifier("HighBP"),
        "lightgbm": ColumnProbabilityClassifier("HighChol"),
    }
    monkeypatch.setattr(training, "candidate_models", lambda: models)
    monkeypatch.setattr(training, "TOP_K_TO_TUNE", 0)
    # Calibration is tested separately; preserve these controlled probabilities.
    monkeypatch.setattr(training, "calibrate_model", lambda model, X, y: model)
    return X, y, models


def test_training_selects_saves_and_loads_fitted_ensemble(training_case, monkeypatch, tmp_path):
    X, y, _ = training_case
    X_dev, X_test, y_dev, _ = train_test_split(
        X, y, test_size=training.TEST_SIZE, random_state=training.RANDOM_STATE, stratify=y
    )
    X_train, _, _, _ = train_test_split(
        X_dev,
        y_dev,
        test_size=training.VALIDATION_SIZE,
        random_state=training.RANDOM_STATE,
        stratify=y_dev,
    )
    selected = False
    select = training.select_screening_candidate
    evaluate = training.evaluate_model

    def select_before_test(*args):
        nonlocal selected
        name = select(*args)
        selected = True
        return name

    def evaluate_after_selection(model, rows, labels, threshold=None):
        if set(rows.index) & set(X_test.index):
            assert selected, "Test data must not be scored before validation selects the model."
        return evaluate(model, rows, labels, threshold=threshold)

    monkeypatch.setattr(training, "select_screening_candidate", select_before_test)
    monkeypatch.setattr(training, "evaluate_model", evaluate_after_selection)
    metadata = training.train_production_model(
        X, y, "synthetic.csv", tmp_path, minimum_precision=0.9
    )

    assert metadata["selected_model"] == "blend_mlp0.75_lightgbm0.25"
    assert len(metadata["ensemble_candidates"]) == 3
    for name, config in metadata["ensemble_candidates"].items():
        assert "cv" not in metadata["metrics"][name]
        assert metadata["metrics"][name]["ensemble"] == config
        assert metadata["metrics"][name]["validation"]["precision"] == 1.0

    restored = RiskModel().load_artifact(tmp_path / "risk_model.joblib")
    assert isinstance(restored.model, ProbabilityEnsemble)
    assert restored.model.weights == [0.75, 0.25]
    for member in restored.model.estimators:
        assert set(member.fit_indices_) == set(X_train.index)
    expected = (
        0.75 * restored.model.estimators[0].predict_proba(X_test)[:, 1]
        + 0.25 * restored.model.estimators[1].predict_proba(X_test)[:, 1]
    )
    np.testing.assert_allclose(restored.model.predict_proba(X_test)[:, 1], expected)
    assert restored.artifact_metadata == metadata
    assert json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8")) == metadata
    assert "MLP weight: 0.75" in (tmp_path / "model_card.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("missing_member", ["mlp", "lightgbm"])
def test_training_without_both_members_keeps_single_model_path(
    training_case, missing_member, tmp_path
):
    X, y, models = training_case
    models.pop(missing_member)
    metadata = training.train_production_model(X, y, "synthetic.csv", tmp_path)

    assert metadata["selected_model"] == next(iter(models))
    assert metadata["ensemble_candidates"] == {}
    assert "ensemble" not in metadata
    assert not isinstance(joblib.load(tmp_path / "risk_model.joblib")["model"], ProbabilityEnsemble)


def test_training_does_not_force_ensemble_over_better_single_model(training_case, tmp_path):
    X, y, _ = training_case
    X["HighBP"] = np.where(y == 1, 0.95, 0.05)
    X["HighChol"] = 1 - X["HighBP"]
    metadata = training.train_production_model(X, y, "synthetic.csv", tmp_path)

    assert metadata["selected_model"] == "mlp"
    assert len(metadata["ensemble_candidates"]) == 3
    assert "ensemble" not in metadata


def test_infeasible_ensemble_search_preserves_artifacts_and_does_not_score_test(
    training_case, monkeypatch, tmp_path
):
    X, y, _ = training_case
    X[["HighBP", "HighChol"]] = 0.5
    _, X_test = train_test_split(
        X, test_size=training.TEST_SIZE, random_state=training.RANDOM_STATE, stratify=y
    )
    evaluate = training.evaluate_model

    def forbid_test(model, rows, labels, threshold=None):
        assert not set(rows.index) & set(X_test.index)
        return evaluate(model, rows, labels, threshold=threshold)

    monkeypatch.setattr(training, "evaluate_model", forbid_test)
    originals = {
        "risk_model.joblib": b"existing model",
        "metrics.json": b"existing metrics",
        "model_card.md": b"existing card",
    }
    for name, content in originals.items():
        (tmp_path / name).write_bytes(content)
    with pytest.raises(ValueError, match="No candidate meets"):
        training.train_production_model(X, y, "synthetic.csv", tmp_path, minimum_precision=0.99)
    for name, content in originals.items():
        assert (tmp_path / name).read_bytes() == content
