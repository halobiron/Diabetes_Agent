import numpy as np

TRAIL_PASSAGE_FIELDS = (
    "evidence_id",
    "text",
    "source_title",
    "publisher",
    "year",
    "url",
    "lang",
    "relevance",
    "supports",
)


class FeatureExplainer:
    def __init__(self, risk_model):
        self.risk_model = risk_model

    def explain(self, patient):
        """How much the estimate moves when one input is set back to its training median."""
        row = self.risk_model.feature_frame(patient)
        values = self._sensitivity_values(row)
        defaulted = set(patient.get("defaulted_fields", []))
        impacts = []
        for feature, value, impact in zip(self.risk_model.feature_names, row.iloc[0], values):
            if feature in defaulted:  # NaN in the row, which JSON cannot carry.
                value = self.risk_model.default_values[feature]
            if np.isclose(impact, 0.0):
                direction = "no effect"
            else:
                direction = "raises risk" if impact > 0 else "lowers risk"
            impacts.append(
                {
                    "feature": feature,
                    "value": float(value),
                    "impact": float(impact),
                    "direction": direction,
                    "magnitude": abs(float(impact)),
                    # True when the caller gave no value; `value` is then only a placeholder.
                    "defaulted": feature in defaulted,
                }
            )

        impacts.sort(key=lambda item: item["magnitude"], reverse=True)
        return {"method": "sensitivity", "features": impacts}

    def _sensitivity_values(self, row):
        base_probability = self.risk_model.probability(row)
        values = []
        for feature in self.risk_model.feature_names:
            if row[feature].isna().iloc[0]:  # Not answered: nothing here drove the score.
                values.append(0.0)
                continue
            # Integer symptom columns can have a fractional training median.
            # pandas 3 rejects assigning that reference into an int64 column.
            baseline_row = row.astype(float)
            baseline_row.loc[:, feature] = self.risk_model.default_values[feature]
            baseline_probability = self.risk_model.probability(baseline_row)
            values.append(base_probability - baseline_probability)

        return values


def evidence_trail(feature_explanation, retrieved_context, limit=4):
    """For each top risk-raising driver, the retrieved passages the knowledge graph ties to it.

    Drivers the patient did not supply (model defaults) are skipped, and a driver with no
    linked passage keeps an empty `evidence` list instead of borrowing an unrelated one.
    """
    trail = []
    for item in feature_explanation.get("features", []):
        if item["impact"] <= 0 or item.get("defaulted"):
            continue
        trail.append(
            {
                "feature": item["feature"],
                "value": item.get("value"),
                "impact": item["impact"],
                "evidence": [
                    {key: passage.get(key) for key in TRAIL_PASSAGE_FIELDS}
                    for passage in retrieved_context
                    if item["feature"] in passage.get("factors", [])
                ],
            }
        )
        if len(trail) == limit:
            break
    return trail
