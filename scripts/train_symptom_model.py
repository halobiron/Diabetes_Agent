"""Train the symptom model on UCI 529 with two constraints the small sample cannot teach.

1. More symptoms (or a higher age) never lower the estimate: monotonic gradient boosting.
2. Sex is not an input (see `models.symptoms.SYMPTOM_FEATURES`).

Rows that are identical once sex is removed stay in the same split and the same fold.
The holdout has been looked at in earlier versions, so it is not a new independent test; the
repeated grouped cross-validation is the better guide to performance.
"""

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold

from models.symptoms import SOURCE_URL, SYMPTOM_FEATURES, SYMPTOM_FIELDS, load_symptom_data
from models.training_pipeline import evaluate_model, high_risk_cutoff

SEED = 42
THRESHOLD = 0.5  # the operating point approved for the previous symptom model
CV_REPEATS = 5
PRECISION_MIN, RECALL_MIN = 0.5, 0.8


def build_model():
    return CalibratedClassifierCV(
        HistGradientBoostingClassifier(
            max_iter=60,
            learning_rate=0.08,
            min_samples_leaf=10,
            monotonic_cst=[1] * len(SYMPTOM_FEATURES),
            random_state=SEED,
        ),
        method="sigmoid",
        cv=3,
    )


def cross_validate(X, y, groups):
    """Out-of-fold metrics at the fixed threshold, over several grouped 5-fold splits."""
    rows = []
    for seed in range(CV_REPEATS):
        p = np.zeros(len(X))
        folds = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
        for train, test in folds.split(X, y, groups):
            model = build_model().fit(X.iloc[train], y.iloc[train])
            p[test] = model.predict_proba(X.iloc[test])[:, 1]
        flagged = p >= THRESHOLD
        rows.append(
            {
                "roc_auc": roc_auc_score(y, p),
                "precision": precision_score(y, flagged),
                "recall": recall_score(y, flagged),
                "specificity": recall_score(1 - y, ~flagged),
            }
        )
    return {
        name: {
            "mean": round(float(np.mean([r[name] for r in rows])), 4),
            "std": round(float(np.std([r[name] for r in rows])), 4),
        }
        for name in rows[0]
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, default=ROOT / "artifacts")
    mode.add_argument(
        "--compare-only",
        action="store_true",
        help="Compare four neural families with two tree models, then check the monotonic "
        "residual candidate. Requires PyTorch. Leaves the serving model unchanged.",
    )
    args = parser.parse_args()

    if args.compare_only:
        # The default training path and application do not require PyTorch.
        from scripts import compare_symptom_dl, verify_symptom_dl

        compare_symptom_dl.main()
        verify_symptom_dl.main()
        return 0

    path = ROOT / "data/train/symptoms/diabetes_data_upload.csv"
    X, y, raw_count = load_symptom_data(path)
    groups = X.groupby(SYMPTOM_FEATURES).ngroup().to_numpy()
    folds = [
        test
        for _, test in StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED).split(
            X, y, groups
        )
    ]
    test_rows, validation_rows = folds[0], folds[1]
    train_rows = np.sort(np.concatenate(folds[2:]))

    model = build_model().fit(X.iloc[train_rows], y.iloc[train_rows])
    X_val, y_val = X.iloc[validation_rows], y.iloc[validation_rows]
    validation = evaluate_model(model, X_val, y_val, THRESHOLD)
    test = evaluate_model(model, X.iloc[test_rows], y.iloc[test_rows], THRESHOLD)
    cv = cross_validate(X, y, groups)
    passed = all(
        m["precision"] >= PRECISION_MIN and m["recall"] >= RECALL_MIN for m in (validation, test)
    )
    high_min = high_risk_cutoff(
        y_val, model.predict_proba(X_val)[:, 1], THRESHOLD, min_precision=0.9
    )
    selected = "monotonic_hist_gradient_boosting"
    now = datetime.now(timezone.utc)
    report = {
        "split_seed": SEED,
        "split_method": "grouped by age and symptoms, stratified",
        "deduplicate_before_split": True,
        "raw_rows": raw_count,
        "unique_rows": len(X),
        "train_indices": train_rows.tolist(),
        "validation_indices": validation_rows.tolist(),
        "test_indices": test_rows.tolist(),
        "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "test_status": "reused holdout; not a new independent test",
        "source": SOURCE_URL,
        "license": "CC BY 4.0",
        "doi": "10.24432/C5VG8H",
        "selected_model": selected,
        "task": "symptoms",
        "dataset_slug": "uci/early-stage-diabetes-risk-prediction",
        "rows_total": len(X),
        "calibration": "sigmoid_cv3",
        "selection_method": "single constrained model; fixed 0.5 threshold",
        "constraints": "age and every symptom can only raise the estimate; sex is not an input",
        "model_version": f"symptoms-{now:%Y%m%d%H%M%S}",
        "selected_threshold": THRESHOLD,
        "risk_bands": {"low_max": THRESHOLD, "high_min": high_min},
        "feature_names": SYMPTOM_FEATURES,
        "rows_train": len(train_rows),
        "rows_validation": len(validation_rows),
        "rows_test": len(test_rows),
        "validation": validation,
        "test": test,
        "metrics": {selected: {"validation": validation, "test": test}},
        "cross_validation": {"folds": 5, "repeats": CV_REPEATS, "grouped": True, **cv},
        "acceptance": {
            "precision_min": PRECISION_MIN,
            "recall_min": RECALL_MIN,
            "passed": passed,
        },
        "positive_share": round(float(y.mean()), 4),
        "scope": "one small Bangladesh hospital dataset; not external or Vietnamese validation",
        "prevalence_warning": (
            "69% of the sample is positive, so the score is not a population probability; "
            "show the risk level, not the percentage"
        ),
        "created_at": now.isoformat(),
    }
    print(json.dumps({k: v for k, v in report.items() if "indices" not in k}, indent=1))
    if not passed:
        print("Acceptance gate failed; no file was written.")
        return 2
    args.output.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": model,
            "metadata": report,
            "feature_names": SYMPTOM_FEATURES,
            # Explanations compare each answer with "no symptom", not with the typical patient.
            "default_values": {
                "age": float(X.iloc[train_rows]["age"].median()),
                **{name: 0.0 for name in SYMPTOM_FIELDS},
            },
            "training_frame": X.iloc[train_rows].copy(),
        },
        args.output / "symptom_model.joblib",
    )
    (args.output / "symptom_metrics.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
