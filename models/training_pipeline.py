"""Local training pipeline: CV, tuning, calibration and probability ensembles."""

from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_class_weight

from models.mlp import TorchMLPClassifier
from models.screening import (
    ProbabilityEnsemble,
    screening_threshold,
    select_screening_candidate,
)

try:
    from lightgbm import LGBMClassifier

    HAS_LIGHTGBM = True
except Exception:
    HAS_LIGHTGBM = False

HAS_TORCH = importlib.util.find_spec("torch") is not None

FEATURE_NAMES = [
    "HighBP",
    "HighChol",
    "CholCheck",
    "BMI",
    "Smoker",
    "Stroke",
    "HeartDiseaseorAttack",
    "PhysActivity",
    "Fruits",
    "Veggies",
    "HvyAlcoholConsump",
    "AnyHealthcare",
    "NoDocbcCost",
    "GenHlth",
    "MentHlth",
    "PhysHlth",
    "DiffWalk",
    "Sex",
    "Age",
    "Education",
    "Income",
]
DATASET_SLUG = "alexteboul/diabetes-health-indicators-dataset"
PREFERRED_CSV_NAMES = [
    "diabetes_binary_health_indicators_BRFSS2015.csv",
    "diabetes_binary_5050split_health_indicators_BRFSS2015.csv",
]
TARGET_COLUMN = "Diabetes_binary"
RANDOM_STATE = 42
TEST_SIZE = 0.2
VALIDATION_SIZE = 0.25  # of the non-test rows -> 60/20/20 train/validation/test
CV_FOLDS = 5
TUNE_ITERATIONS = 12
TOP_K_TO_TUNE = 2
ENSEMBLE_MLP_WEIGHTS = (0.75, 0.5, 0.25)
HIGH_RISK_MIN_PRECISION = 0.5  # "High" band: at least half of flagged validation cases are positive


def resolve_data_path(path):
    data_path = Path(path)
    if data_path.is_file():
        return data_path

    candidates = [data_path / name for name in PREFERRED_CSV_NAMES]
    candidates.extend(sorted(data_path.glob("*.csv")))
    for candidate in candidates:
        if candidate.is_file() and TARGET_COLUMN in pd.read_csv(candidate, nrows=0).columns:
            return candidate

    raise FileNotFoundError(
        f"No CSV with '{TARGET_COLUMN}' for binary training found at {data_path}"
    )


def load_dataset_from_path(path):
    data_path = resolve_data_path(path)
    df = pd.read_csv(data_path)
    missing = [column for column in [TARGET_COLUMN, *FEATURE_NAMES] if column not in df]
    if missing:
        raise ValueError(f"Dataset is missing required columns: {', '.join(missing)}")
    if not df[TARGET_COLUMN].isin([0, 1]).all():
        raise ValueError(f"'{TARGET_COLUMN}' must contain only 0/1 for binary training.")
    return data_path, df[FEATURE_NAMES].copy(), df[TARGET_COLUMN].astype(int)


def class_sample_weight(y):
    classes = np.array(sorted(y.unique()))
    weights = compute_class_weight(class_weight="balanced", classes=classes, y=y)
    lookup = dict(zip(classes, weights))
    return y.map(lookup).to_numpy()


def uses_sample_weight(model_name):
    return model_name in {"hist_gradient_boosting", "random_forest", "lightgbm"}


def candidate_models():
    models = {
        "logistic_regression": Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "classifier",
                    LogisticRegression(
                        class_weight="balanced",
                        max_iter=2000,
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
        "hist_gradient_boosting": HistGradientBoostingClassifier(
            early_stopping=True,
            l2_regularization=0.1,
            learning_rate=0.05,
            max_iter=300,
            random_state=RANDOM_STATE,
        ),
        "random_forest": RandomForestClassifier(
            class_weight="balanced_subsample",
            max_depth=14,
            min_samples_leaf=8,
            n_estimators=180,
            n_jobs=-1,
            random_state=RANDOM_STATE,
        ),
    }
    if HAS_LIGHTGBM:
        models["lightgbm"] = LGBMClassifier(
            class_weight="balanced",
            learning_rate=0.05,
            n_estimators=300,
            num_leaves=31,
            random_state=RANDOM_STATE,
            verbose=-1,
        )
    if HAS_TORCH:
        models["mlp"] = Pipeline(
            [
                ("scaler", StandardScaler()),
                ("classifier", TorchMLPClassifier(random_state=RANDOM_STATE)),
            ]
        )
    return models


def tuning_grids():
    return {
        "hist_gradient_boosting": {
            "learning_rate": [0.03, 0.05, 0.08],
            "max_iter": [250, 350, 450],
            "max_depth": [None, 8, 12],
            "min_samples_leaf": [10, 20, 40],
            "l2_regularization": [0.0, 0.1, 0.5],
        },
        "lightgbm": {
            "learning_rate": [0.03, 0.05, 0.08],
            "n_estimators": [200, 300, 400],
            "num_leaves": [31, 63, 95],
            "min_child_samples": [20, 40, 80],
            "subsample": [0.8, 1.0],
            "colsample_bytree": [0.8, 1.0],
        },
        "mlp": {
            "classifier__hidden_layers": [(64, 32), (128, 64), (256, 128)],
            "classifier__dropout": [0.1, 0.2, 0.3],
            "classifier__learning_rate": [3e-4, 1e-3, 3e-3],
            "classifier__weight_decay": [1e-5, 1e-4, 1e-3],
        },
    }


def fit_estimator(name, model, X_train, y_train, sample_weight):
    if uses_sample_weight(name):
        model.fit(X_train, y_train, sample_weight=sample_weight)
    else:
        model.fit(X_train, y_train)
    return model


def cross_val_roc_auc(name, model, X, y, sample_weight):
    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    scores = []
    for train_idx, val_idx in cv.split(X, y):
        estimator = clone(model)
        sw = sample_weight[train_idx] if sample_weight is not None else None
        fit_estimator(
            name,
            estimator,
            X.iloc[train_idx],
            y.iloc[train_idx],
            sw,
        )
        y_prob = estimator.predict_proba(X.iloc[val_idx])[:, 1]
        scores.append(roc_auc_score(y.iloc[val_idx], y_prob))
    return {
        "roc_auc_mean": round(float(np.mean(scores)), 5),
        "roc_auc_std": round(float(np.std(scores)), 5),
    }


def tune_model(name, model, X_train, y_train, sample_weight):
    grid = tuning_grids().get(name)
    if not grid:
        return model, {}

    search = RandomizedSearchCV(
        model,
        param_distributions=grid,
        n_iter=TUNE_ITERATIONS,
        scoring="roc_auc",
        cv=3,
        random_state=RANDOM_STATE,
        n_jobs=1 if name == "mlp" else -1,  # one process owns the GPU
        verbose=0,
    )
    if uses_sample_weight(name):
        search.fit(X_train, y_train, sample_weight=sample_weight)
    else:
        search.fit(X_train, y_train)
    return search.best_estimator_, {
        "best_params": search.best_params_,
        "cv_roc_auc": round(float(search.best_score_), 5),
    }


def calibrate_model(model, X_train, y_train):
    calibrated = CalibratedClassifierCV(model, method="isotonic", cv=3)
    calibrated.fit(X_train, y_train)
    return calibrated


def best_f1_threshold(y_true, y_prob):
    precision, recall, thresholds = precision_recall_curve(y_true, y_prob)
    if len(thresholds) == 0:
        return 0.5

    precision = precision[:-1]
    recall = recall[:-1]
    denominator = precision + recall
    f1_scores = np.divide(
        2 * precision * recall,
        denominator,
        out=np.zeros_like(denominator),
        where=denominator != 0,
    )
    return thresholds[int(np.argmax(f1_scores))]


def high_risk_cutoff(y_true, y_prob, low_max, min_precision=HIGH_RISK_MIN_PRECISION):
    """Lowest probability above low_max whose flagged cases reach min_precision."""
    precision, _recall, thresholds = precision_recall_curve(y_true, y_prob)
    candidates = [
        float(t) for p, t in zip(precision[:-1], thresholds) if p >= min_precision and t > low_max
    ]
    return min(candidates) if candidates else None


def evaluate_model(model, X_test, y_test, threshold=None):
    """Score a model; pick the F1 threshold from this data only when none is given."""
    y_prob = model.predict_proba(X_test)[:, 1]
    default_pred = (y_prob >= 0.5).astype(int)
    if threshold is None:
        threshold = best_f1_threshold(y_test, y_prob)
    tuned_pred = (y_prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_test, tuned_pred).ravel()
    return {
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 5),
        "average_precision": round(float(average_precision_score(y_test, y_prob)), 5),
        "brier_score": round(float(brier_score_loss(y_test, y_prob)), 5),
        "accuracy_at_0_5": round(float(accuracy_score(y_test, default_pred)), 5),
        "precision_at_0_5": round(float(precision_score(y_test, default_pred, zero_division=0)), 5),
        "recall_at_0_5": round(float(recall_score(y_test, default_pred, zero_division=0)), 5),
        "f1_at_0_5": round(float(f1_score(y_test, default_pred, zero_division=0)), 5),
        "selected_threshold": float(threshold),
        "accuracy": round(float(accuracy_score(y_test, tuned_pred)), 5),
        "precision": round(float(precision_score(y_test, tuned_pred, zero_division=0)), 5),
        "recall": round(float(recall_score(y_test, tuned_pred, zero_division=0)), 5),
        "f1": round(float(f1_score(y_test, tuned_pred, zero_division=0)), 5),
        "confusion_matrix": {
            "true_negative": int(tn),
            "false_positive": int(fp),
            "false_negative": int(fn),
            "true_positive": int(tp),
        },
    }


def rank_models(cv_results):
    return sorted(
        cv_results.items(),
        key=lambda item: (item[1]["roc_auc_mean"], -item[1]["roc_auc_std"]),
        reverse=True,
    )


def train_production_model(
    X,
    y,
    data_path,
    output_dir,
    explanation_sample_size=2500,
    minimum_recall=0.8,
    minimum_precision=0.5,
):
    """Compare calibrated single models and MLP/LightGBM blends on validation.

    Both ensemble members are fitted using training rows only. Validation chooses
    the model, blend weight and threshold before test evaluation. An infeasible
    search raises without replacing existing artifacts.
    """
    if not 0 < minimum_recall <= 1:
        raise ValueError("minimum_recall must be in (0, 1].")
    if not 0 < minimum_precision <= 1:
        raise ValueError("minimum_precision must be in (0, 1].")
    X_dev, X_test, y_dev, y_test = train_test_split(
        X,
        y,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=y,
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_dev,
        y_dev,
        test_size=VALIDATION_SIZE,
        random_state=RANDOM_STATE,
        stratify=y_dev,
    )
    sample_weight = class_sample_weight(y_train)
    base_models = candidate_models()

    cv_results = {}
    for name, model in base_models.items():
        cv_results[name] = cross_val_roc_auc(name, model, X_train, y_train, sample_weight)
        print(f"CV {name}: {cv_results[name]}")

    ranked = rank_models(cv_results)
    tune_targets = {name for name, _ in ranked[:TOP_K_TO_TUNE]}

    final_models = {}
    tuning_metadata = {}
    validation_metrics = {}
    selection_metrics = {}

    for name, model in base_models.items():
        estimator = clone(model)
        if name in tune_targets:
            estimator, tuning_metadata[name] = tune_model(
                name, estimator, X_train, y_train, sample_weight
            )
        else:
            fit_estimator(name, estimator, X_train, y_train, sample_weight)

        final_models[name] = calibrate_model(estimator, X_train, y_train)

    # Blend the fitted, calibrated members; do not refit them on validation/test.
    ensemble_candidates = {}
    if {"mlp", "lightgbm"}.issubset(final_models):
        for mlp_weight in ENSEMBLE_MLP_WEIGHTS:
            lightgbm_weight = 1.0 - mlp_weight
            name = f"blend_mlp{mlp_weight:g}_lightgbm{lightgbm_weight:g}"
            final_models[name] = ProbabilityEnsemble(
                estimators=[final_models["mlp"], final_models["lightgbm"]],
                weights=[mlp_weight, lightgbm_weight],
            )
            ensemble_candidates[name] = {
                "members": ["mlp", "lightgbm"],
                "mlp_weight": mlp_weight,
                "lightgbm_weight": lightgbm_weight,
            }

    for name, model in final_models.items():
        probabilities = model.predict_proba(X_val)[:, 1]
        threshold = screening_threshold(y_val, probabilities, minimum_recall)
        validation_metrics[name] = evaluate_model(model, X_val, y_val, threshold=threshold)
        selection_metrics[name] = {
            **validation_metrics[name],
            "precision": float(precision_score(y_val, probabilities >= threshold)),
            "recall": float(recall_score(y_val, probabilities >= threshold)),
        }

    # Model and threshold are fixed on validation; test is scored once, afterwards.
    selected_name = select_screening_candidate(selection_metrics, minimum_recall, minimum_precision)
    selected_threshold = validation_metrics[selected_name]["selected_threshold"]
    # Binary flag = prob >= selected_threshold. Low/Medium/High bands are derived from it:
    # Low < selected_threshold <= Medium < high_min <= High (both cut points fixed on validation).
    high_min = high_risk_cutoff(
        y_val,
        final_models[selected_name].predict_proba(X_val)[:, 1],
        selected_threshold,
    )
    risk_bands = {
        "low_max": selected_threshold,
        "high_min": high_min,
        "high_min_rule": f"lowest validation probability with precision >= {HIGH_RISK_MIN_PRECISION}",
    }

    model_metrics = {}
    for name, model in final_models.items():
        threshold = validation_metrics[name]["selected_threshold"]
        model_metrics[name] = {
            # Blend weights are selected on validation, not measured by base-model CV.
            **({"cv": cv_results[name]} if name in cv_results else {}),
            **({"tuning": tuning_metadata[name]} if tuning_metadata.get(name) else {}),
            **({"ensemble": ensemble_candidates[name]} if name in ensemble_candidates else {}),
            "validation": validation_metrics[name],
            "test": evaluate_model(model, X_test, y_test, threshold=threshold),
        }

    trained_at = datetime.now(timezone.utc)
    metadata = {
        "schema_version": 2,
        "trained_at": trained_at.isoformat(),
        "model_version": f"{selected_name}-{trained_at:%Y%m%d%H%M%S}",
        "dataset_slug": DATASET_SLUG,
        "dataset_path": str(data_path),
        "target": TARGET_COLUMN,
        "rows_total": int(len(X)),
        "rows_train": int(len(X_train)),
        "rows_validation": int(len(X_val)),
        "rows_test": int(len(X_test)),
        "selected_threshold": selected_threshold,
        "risk_bands": risk_bands,
        "feature_names": FEATURE_NAMES,
        "selected_model": selected_name,
        "selection_method": (
            f"{CV_FOLDS}-fold_cv_tuning_then_single_models_and_mlp_lightgbm_blends_"
            "validation_max_precision_at_recall_"
            f"{minimum_recall}_then_holdout_test"
        ),
        "minimum_validation_recall": minimum_recall,
        "minimum_validation_precision": minimum_precision,
        "calibration": "isotonic_cv3",
        "tuned_models": sorted(tune_targets),
        "lightgbm_available": HAS_LIGHTGBM,
        "ensemble_candidates": ensemble_candidates,
        **(
            {"ensemble": ensemble_candidates[selected_name]}
            if selected_name in ensemble_candidates
            else {}
        ),
        "metrics": model_metrics,
        "sklearn_version": sklearn.__version__,
    }

    training_frame = X_train.sample(
        n=min(explanation_sample_size, len(X_train)),
        random_state=RANDOM_STATE,
    )
    artifact = {
        "schema_version": 2,
        # If a blend won validation, this is the ProbabilityEnsemble itself,
        # including both fitted members. RiskModel.load_artifact restores it.
        "model": final_models[selected_name],
        "feature_names": FEATURE_NAMES,
        "default_values": X_train.median(numeric_only=True).to_dict(),
        "training_frame": training_frame,
        "metadata": metadata,
    }

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, output_dir / "risk_model.joblib")
    (output_dir / "metrics.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    write_model_card(output_dir / "model_card.md", metadata)

    print(f"Selected model: {selected_name}")
    print(json.dumps(model_metrics[selected_name], indent=2))
    print(f"Saved outputs under {output_dir}")
    return metadata


def write_model_card(path, metadata):
    metrics = metadata["metrics"][metadata["selected_model"]]
    test = metrics["test"]
    cv = metrics.get("cv")
    cv_note = (
        f"{cv['roc_auc_mean']} (+/- {cv['roc_auc_std']})"
        if cv
        else "not measured for this ensemble; selected on validation"
    )
    ensemble_note = ""
    if ensemble := metadata.get("ensemble"):
        ensemble_note = (
            "\n## Probability Ensemble\n\n"
            f"- Members: {', '.join(ensemble.get('members', ['mlp', 'lightgbm']))}\n"
            f"- MLP weight: {ensemble['mlp_weight']}\n"
            f"- LightGBM weight: {ensemble['lightgbm_weight']}\n"
            "- Members fitted and calibrated on training data; blend weight and threshold "
            "selected on validation.\n"
        )
    optimization_note = ""
    if metadata.get("optimization"):
        optimization_note = """
## Operating-point tradeoff

The experimental target is recall >= 0.80 on validation, maximizing precision
subject to this constraint. This is not a clinically approved target.
The historical test split is reused for a paired comparison, not a new external
validation set. See the metrics.json saved alongside this model card for model
metrics. Intermediate experiment outputs and a separate baseline artifact are
optional local outputs; they may have been removed during cleanup.
Higher recall comes with more false positives and lower precision/accuracy/F1
at the screening threshold. Ranking gains are small; do not describe them as a
large model improvement. Historical integration tests and screenshots predate
this artifact and must not be represented as reruns of the optimized model.
"""
    verification = metadata.get("verification")
    if verification:
        optimization_note += (
            f"\n## Regression verification\n\n"
            f"- Passed: {verification['passed']}\n"
            f"- Warnings: {verification['warnings']}\n"
            f"- Duration: {verification['duration_seconds']} seconds\n"
            "- Includes real local Neo4j and API acceptance tests.\n"
            "- Coverage was not remeasured in this run.\n"
        )
    path.write_text(
        f"""# Healthcare Diabetes Risk Model Card

## Intended Use

This model estimates diabetes risk from CDC BRFSS health indicators for an educational
healthcare AI prototype. It is not a diagnostic medical device.

## Dataset

- Source: Kaggle `{DATASET_SLUG}`
- Target: `{TARGET_COLUMN}`
- Rows: {metadata["rows_total"]}
- Features: {len(metadata["feature_names"])}

## Training

- Selection: {metadata["selection_method"]}
- Hyperparameter tuning: {", ".join(metadata["tuned_models"]) or "none"}
- Probability calibration: {metadata["calibration"]}
- LightGBM included: {metadata["lightgbm_available"]}

## Selected Model

- Model: `{metadata["selected_model"]}`
- CV ROC AUC: {cv_note}
- Validation ROC AUC (selection): {metrics["validation"]["roc_auc"]}
- Holdout test ROC AUC: {test["roc_auc"]}
- Average precision: {test["average_precision"]}
- Brier score: {test["brier_score"]}
- Threshold (chosen on validation): {test["selected_threshold"]}
- Test F1 at that threshold: {test["f1"]}
- Test precision / recall: {test["precision"]} / {test["recall"]}
{ensemble_note}
{optimization_note}
""".rstrip()
        + "\n",
        encoding="utf-8",
    )
