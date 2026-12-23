"""Adjust the lifestyle model on NHANES 2011-2016, then test it once on 2017-March 2020.

    python scripts/calibrate_with_nhanes.py               # fit, choose thresholds
    python scripts/calibrate_with_nhanes.py --final-test  # score the untouched cycle, once

The final test refuses to run twice, and the fit refuses to change after it: thresholds
picked with knowledge of the test result would make that result meaningless.
All figures use the survey weights.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score
from sklearn.model_selection import GroupKFold

from models.adjustment import adjust, fit_adjustment
from models.nhanes import DEVELOPMENT_CYCLES, FINAL_TEST_CYCLES, load_people
from models.risk_model import RiskModel

ARTIFACTS = ROOT / "artifacts"
MODEL = ARTIFACTS / "risk_model.joblib"
ADJUSTMENT = ARTIFACTS / "nhanes_adjustment.json"
METRICS = ARTIFACTS / "nhanes_metrics.json"
TARGET_RECALL = 0.8
HIGH_MIN_PRECISION = 0.5
FOLDS = 5
BOOTSTRAPS = 500
SEED = 42
PEOPLE_PER_BATCH = 2000

# Conditions agreed before the final test was scored; also no group may be detected less often.
MINIMUM_TEST_RECALL = 0.78
MAXIMUM_CALIBRATION_GAP = 0.02
GROUPS = {
    "under_40": lambda people: people["age"] < 40,
    "from_65": lambda people: people["age"] >= 65,
    "bmi_under_25": lambda people: people["BMI"] < 25,
    "asian": lambda people: people["asian"],
    "undiagnosed": lambda people: people["undiagnosed"] == 1,
}


def base_probabilities(model, people):
    """`RiskModel.probability` for many people at once: unknown inputs are averaged."""
    inputs = people[model.feature_names]
    background = {age: model._background_rows(age) for age in inputs["Age"].unique()}
    results = []
    for start in range(0, len(inputs), PEOPLE_PER_BATCH):
        batch = inputs.iloc[start : start + PEOPLE_PER_BATCH]
        others = pd.concat([background[age] for age in batch["Age"]], ignore_index=True)
        size = len(others) // len(batch)
        rows = batch.loc[batch.index.repeat(size)].reset_index(drop=True)
        scores = model.model.predict_proba(rows.where(rows.notna(), others))[:, 1]
        results.append(scores.reshape(-1, size).mean(axis=1))
    return np.concatenate(results)


def cross_fitted(base, people):
    """Estimates from formulas that never saw the person's cluster: as answered, and with
    the family question left blank."""
    answered, blank = np.zeros(len(people)), np.zeros(len(people))
    for train, held_out in GroupKFold(FOLDS).split(base, groups=people["cluster"]):
        fitted = people.iloc[train]
        formulas = fit_adjustment(
            base[train], fitted["family_history"], fitted["diabetes"], fitted["weight"]
        )
        family = people["family_history"].iloc[held_out]
        answered[held_out] = adjust(base[held_out], family, formulas)
        blank[held_out] = adjust(base[held_out], np.full(len(family), np.nan), formulas)
    return answered, blank


def choose_bands(y, probability, weight):
    """Same rules as the BRFSS model: recall target for Low, precision target for High."""
    precision, recall, thresholds = precision_recall_curve(y, probability, sample_weight=weight)
    reaches_recall = np.flatnonzero(recall[:-1] >= TARGET_RECALL)
    low_max = float(thresholds[max(reaches_recall, key=lambda i: (precision[i], thresholds[i]))])
    high = thresholds[(precision[:-1] >= HIGH_MIN_PRECISION) & (thresholds > low_max)]
    if not len(high):
        raise ValueError("No threshold reaches the precision required for the High level.")
    return {"low_max": low_max, "high_min": float(high.min())}


def report(people, probability, bands):
    y, weight = people["diabetes"].to_numpy(), people["weight"].to_numpy()
    flagged = probability >= bands["low_max"]

    def share(values, mask):
        return round(float(np.average(values[mask], weights=weight[mask])), 4)

    everyone, sick = np.ones(len(y), bool), y == 1
    return {
        "roc_auc": round(float(roc_auc_score(y, probability, sample_weight=weight)), 4),
        "average_precision": round(
            float(average_precision_score(y, probability, sample_weight=weight)), 4
        ),
        "recall": share(flagged, sick),
        "precision": share(sick, flagged),
        "flagged": share(flagged, everyone),
        "high_level": share(probability >= bands["high_min"], everyone),
        "mean_probability": share(probability, everyone),
        "observed_rate": share(sick, everyone),
        "recall_by_group": {
            name: share(flagged, sick & group(people).to_numpy()) for name, group in GROUPS.items()
        },
    }


def auc_gain_interval(people, new, current):
    """95% interval of the AUC difference, resampling whole survey clusters."""
    rows = list(people.groupby("cluster").indices.values())
    y, weight = people["diabetes"].to_numpy(), people["weight"].to_numpy()
    rng = np.random.default_rng(SEED)
    gains = []
    for _ in range(BOOTSTRAPS):
        sample = np.concatenate([rows[i] for i in rng.integers(0, len(rows), len(rows))])
        gains.append(
            roc_auc_score(y[sample], new[sample], sample_weight=weight[sample])
            - roc_auc_score(y[sample], current[sample], sample_weight=weight[sample])
        )
    return [round(float(v), 4) for v in np.percentile(gains, [2.5, 97.5])]


def compare(people, base, adjusted, without_family, model, bands):
    return {
        "people": len(people),
        "with_diabetes": int(people["diabetes"].sum()),
        "undiagnosed": int(people["undiagnosed"].sum()),
        "group_cases": {
            name: int((group(people) & people["diabetes"].eq(1)).sum())
            for name, group in GROUPS.items()
        },
        "current": report(people, base, model.risk_bands),
        "adjusted": report(people, adjusted, bands),
        "adjusted_family_unanswered": report(people, without_family, bands),
        "auc_gain_95": auc_gain_interval(people, adjusted, base),
    }


def acceptance(result):
    current, adjusted = result["current"], result["adjusted"]
    gap = abs(adjusted["mean_probability"] - adjusted["observed_rate"])
    checks = {
        "auc_higher": result["auc_gain_95"][0] > 0,
        "recall": adjusted["recall"] >= MINIMUM_TEST_RECALL,
        "calibration": gap <= MAXIMUM_CALIBRATION_GAP,
        "no_group_worse": all(
            adjusted["recall_by_group"][name] >= current["recall_by_group"][name] for name in GROUPS
        ),
    }
    return {**checks, "accepted": all(checks.values())}


def write_json(path, content):
    path.write_text(json.dumps(content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def fit(model, people):
    base = base_probabilities(model, people)
    adjusted, without_family = cross_fitted(base, people)
    bands = choose_bands(people["diabetes"], adjusted, people["weight"])
    formulas = fit_adjustment(base, people["family_history"], people["diabetes"], people["weight"])
    adjustment = {
        "base_model_version": model.artifact_metadata["model_version"],
        "fitted_at": datetime.now(timezone.utc).isoformat(),
        "source": "NHANES 2011–2016",
        "formulas": formulas,
        "risk_bands": bands,
    }
    return adjustment, compare(people, base, adjusted, without_family, model, bands)


def final_test(model, people, adjustment):
    base = base_probabilities(model, people)
    adjusted = adjust(base, people["family_history"], adjustment["formulas"])
    without_family = adjust(base, np.full(len(people), np.nan), adjustment["formulas"])
    result = compare(people, base, adjusted, without_family, model, adjustment["risk_bands"])
    return {**result, "acceptance": acceptance(result)}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--final-test", action="store_true")
    args = parser.parse_args()

    metrics = json.loads(METRICS.read_text("utf-8")) if METRICS.is_file() else {}
    if "final_test" in metrics:
        raise SystemExit(f"The final test was already scored; see {METRICS}.")

    model = RiskModel().load_artifact(MODEL)
    if args.final_test:
        adjustment = json.loads(ADJUSTMENT.read_text("utf-8"))
        if adjustment["base_model_version"] != model.artifact_metadata["model_version"]:
            raise SystemExit("The adjustment was fitted for another model version; fit it again.")
        result = metrics["final_test"] = final_test(
            model, load_people(FINAL_TEST_CYCLES), adjustment
        )
        # What the application shows about the adjusted model.
        adjustment["final_test"] = {
            "source": "NHANES 2017–2020",
            "roc_auc": result["adjusted"]["roc_auc"],
        }
    else:
        adjustment, result = fit(model, load_people(DEVELOPMENT_CYCLES))
        metrics["development"] = result
    write_json(ADJUSTMENT, adjustment)
    write_json(METRICS, metrics)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
