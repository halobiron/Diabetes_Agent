"""Correct the BRFSS estimate with what measured HbA1c showed in NHANES.

A logistic step on top of the unchanged model: its log-odds and, when answered, whether a
parent or sibling has diabetes. Unanswered uses its own formula instead of assuming "No".
"""

import numpy as np
from sklearn.linear_model import LogisticRegression

LOGIT_LIMIT = 1e-4  # keeps a probability of exactly 0 or 1 finite


def _logit(probability):
    p = np.clip(np.asarray(probability, dtype=float), LOGIT_LIMIT, 1 - LOGIT_LIMIT)
    return np.log(p / (1 - p))


def _fit_formula(columns, y, weight):
    model = LogisticRegression(penalty=None, max_iter=1000)
    model.fit(np.column_stack(list(columns.values())), y, sample_weight=weight / weight.mean())
    return {
        "intercept": float(model.intercept_[0]),
        **{name: float(value) for name, value in zip(columns, model.coef_[0])},
    }


def fit_adjustment(probability, family_history, y, weight):
    """`family_history` is 1, 0 or NaN; rows without an answer only teach the second formula."""
    logit = _logit(probability)
    family, y, weight = (np.asarray(v, dtype=float) for v in (family_history, y, weight))
    known = ~np.isnan(family)
    return {
        "family_known": _fit_formula(
            {"logit": logit[known], "family_history": family[known]}, y[known], weight[known]
        ),
        "family_unknown": _fit_formula({"logit": logit}, y, weight),
    }


def adjust(probability, family_history, formulas):
    logit = _logit(probability)
    family = np.asarray(family_history, dtype=float)
    known, unknown = formulas["family_known"], formulas["family_unknown"]
    score = np.where(
        np.isnan(family),
        unknown["intercept"] + unknown["logit"] * logit,
        known["intercept"]
        + known["logit"] * logit
        + known["family_history"] * np.nan_to_num(family),
    )
    return 1 / (1 + np.exp(-score))
