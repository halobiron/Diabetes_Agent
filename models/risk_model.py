import json
from pathlib import Path

import joblib
import pandas as pd

from models.adjustment import adjust

# BRFSS HighBP is a self-reported diagnosis, not a reading. A systolic value
# >= 130 mmHg (ACC/AHA stage 1) is used as a proxy when only bp is given.
HIGH_BP_SYSTOLIC_CUTOFF = 130
# People whose real answers stand in for an input the patient left out (see `probability`).
BACKGROUND_ROWS = 100
# Not a BRFSS question: only the NHANES adjustment uses it.
FAMILY_HISTORY = "FamilyHistory"


class RiskModel:
    BRFSS_FEATURE_NAMES = [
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
    VERSION_SUFFIX = "+avg-unanswered"
    # Yes/no request fields -> model feature.
    BINARY_FIELDS = {
        "high_chol": "HighChol",
        "chol_check": "CholCheck",
        "smoker": "Smoker",
        "stroke": "Stroke",
        "heart_disease_or_attack": "HeartDiseaseorAttack",
        "phys_activity": "PhysActivity",
        "fruits": "Fruits",
        "veggies": "Veggies",
        "heavy_alcohol_consump": "HvyAlcoholConsump",
        "any_healthcare": "AnyHealthcare",
        "no_doc_bc_cost": "NoDocbcCost",
        "diff_walk": "DiffWalk",
        "family_history": FAMILY_HISTORY,
    }
    # Other optional request fields -> (model feature, key in the prepared patient, lowest answer).
    NUMBER_FIELDS = {
        "general_health": ("GenHlth", "gen_hlth", 1),
        "mental_health_days": ("MentHlth", "ment_hlth", 0),
        "physical_health_days": ("PhysHlth", "phys_hlth", 0),
        "education": ("Education", "education", 1),
        "income": ("Income", "income", 1),
    }
    # Optional model feature -> its request field, and -> its key in the prepared patient.
    REQUEST_KEYS = {
        **{feature: field for field, feature in BINARY_FIELDS.items()},
        **{feature: field for field, (feature, _key, _low) in NUMBER_FIELDS.items()},
        "Sex": "sex",
    }
    FEATURE_KEYS = {
        **REQUEST_KEYS,
        **{feature: key for feature, key, _low in NUMBER_FIELDS.values()},
    }
    MEASURED_KEYS = {"HighBP": "high_bp", "BMI": "bmi", "Age": "age_bucket"}

    def __init__(self):
        self.model = None
        self.feature_names = []
        self.default_values = {}
        self._background = None
        self.artifact_metadata = {}
        self.adjustment = None

    @staticmethod
    def calculate_bmi(height_cm, weight_kg):
        return weight_kg / (height_cm / 100) ** 2

    def load_artifact(self, path):
        artifact = joblib.load(path)
        self.model = artifact["model"]
        self.feature_names = list(artifact["feature_names"])
        if not set(self.feature_names) <= set(self.BRFSS_FEATURE_NAMES):
            raise ValueError("Model artifact contains unsupported input features; retrain it.")
        self.default_values = {
            key: float(value) for key, value in artifact["default_values"].items()
        }
        self.artifact_metadata = artifact["metadata"]
        # Fixed order, so equal inputs get equal estimates.
        self._background = (
            artifact["training_frame"][self.feature_names]
            .dropna()
            .sample(frac=1, random_state=0, ignore_index=True)
        )
        return self

    def load_adjustment(self, path):
        """Add the NHANES correction (see `models.adjustment`) fitted for the loaded artifact."""
        adjustment = json.loads(Path(path).read_text("utf-8"))
        version = self.artifact_metadata.get("model_version")
        if adjustment["base_model_version"] != version:
            raise ValueError(
                f"{path} was fitted for model {adjustment['base_model_version']}, not {version}; "
                "run scripts/calibrate_with_nhanes.py."
            )
        bands = adjustment["risk_bands"]
        self.adjustment = adjustment["formulas"]
        self.feature_names = [*self.feature_names, FAMILY_HISTORY]
        self.default_values = {**self.default_values, FAMILY_HISTORY: 0.0}
        self.artifact_metadata = {
            **self.artifact_metadata,
            "model_version": f"{version}+nhanes-{adjustment['fitted_at'][:10].replace('-', '')}",
            "risk_bands": bands,
            "selected_threshold": bands["low_max"],
            "adjustment": {key: adjustment[key] for key in ("source", "final_test")},
        }
        return self

    def assess(self, patient_data):
        patient = self.prepare_patient(patient_data)
        return self.probability(self.feature_frame(patient)), patient

    def probability(self, row):
        """Probability for a one-row feature frame (as built by `feature_frame`).

        An input the patient left out is NaN in the row. It is never replaced by one assumed
        answer: the training medians describe a healthy person, so that hid most positives.
        The estimate is instead averaged over the answers real people of about the same age gave.
        """
        if self.adjustment:
            family_history = row[FAMILY_HISTORY].iloc[0]
            base = self._base_probability(row.drop(columns=FAMILY_HISTORY))
            return float(adjust(base, family_history, self.adjustment))
        return self._base_probability(row)

    def _base_probability(self, row):
        unknown = [name for name in row.columns if pd.isna(row[name].iloc[0])]
        if unknown:
            known = row.iloc[0].drop(unknown)
            row = self._background_rows(known["Age"]).assign(**known)
        return float(self.model.predict_proba(row)[:, 1].mean())

    def _background_rows(self, age_bucket):
        """Training rows nearest in age.

        Only age selects them: a what-if change (weight, blood pressure, habits) must be
        scored against the same people as the original answers.
        """
        distance = (self._background["Age"] - age_bucket).abs().sort_values(kind="stable")
        return self._background.loc[distance.index[:BACKGROUND_ROWS]]

    @property
    def risk_bands(self):
        return self.artifact_metadata.get("risk_bands")

    @property
    def decision_threshold(self):
        return self.artifact_metadata.get("selected_threshold")

    @property
    def model_version(self):
        """Artifact version plus how unanswered inputs are scored.

        History only compares estimates of equal versions, and the same trained model gives
        different estimates for the same blanks since they are averaged instead of assumed.
        """
        return f"{self.artifact_metadata['model_version']}{self.VERSION_SUFFIX}"

    def prepare_patient(self, patient_data):
        """Checked model inputs of one patient; the keys of `patient_data` are the API's."""
        answers = {key: value for key, value in patient_data.items() if value is not None}
        has_height_weight = "height_cm" in answers and "weight_kg" in answers
        missing = [name for name in ("age", "bp") if name not in answers]
        if not has_height_weight and "bmi" not in answers:
            missing.append("bmi (or height_cm and weight_kg)")
        if missing:
            raise ValueError(f"Missing required patient fields: {', '.join(missing)}")

        height, weight = (
            float(answers[name]) if name in answers else None for name in ("height_cm", "weight_kg")
        )
        bmi = self.calculate_bmi(height, weight) if has_height_weight else float(answers["bmi"])
        optional = [f for f in self.REQUEST_KEYS if f in self.feature_names]
        prepared = {
            "age": int(answers["age"]),
            "height_cm": height,
            "weight_kg": weight,
            "bmi": round(bmi, 1),
            "bp": int(answers["bp"]),
            "high_bp": int(answers["bp"] >= HIGH_BP_SYSTOLIC_CUTOFF),
            "age_bucket": self._age_to_brfss_bucket(answers["age"]),
            "sex": self._sex(answers.get("sex")),
            "defaulted_fields": [f for f in optional if self.REQUEST_KEYS[f] not in answers],
            "skipped_fields": list(answers.get("skipped_fields", [])),
            "optional_field_count": len(optional),
        }
        # A left-out answer gets the training median here, only as a placeholder: it is listed in
        # `defaulted_fields` and `feature_frame` leaves it as NaN.
        for field, feature in self.BINARY_FIELDS.items():
            prepared[field] = int(answers.get(field, self.default_values.get(feature, 0)))
        for field, (feature, key, lowest) in self.NUMBER_FIELDS.items():
            prepared[key] = int(answers.get(field, self.default_values.get(feature, lowest)))
        return prepared

    def feature_frame(self, patient):
        """One model-input row; inputs the patient left out are NaN (see `probability`)."""
        unknown = set(patient.get("defaulted_fields", []))
        row = {
            feature: float("nan") if feature in unknown else self._feature_value(feature, patient)
            for feature in self.feature_names
        }
        return self.row_frame(row)

    def row_frame(self, row):
        return pd.DataFrame([row], columns=self.feature_names)

    def _feature_value(self, feature, patient):
        return patient[self.MEASURED_KEYS.get(feature) or self.FEATURE_KEYS.get(feature, feature)]

    def _sex(self, value):
        """1 = male, 0 = female, as in BRFSS; accepts every spelling the API does."""
        if value is None:
            return int(self.default_values.get("Sex", 0))
        return int(str(value).lower() in {"male", "m", "1"})

    @staticmethod
    def _age_to_brfss_bucket(age):
        """1 = 18-24, then five-year groups up to 13 = 80 and older."""
        return min(13, max(1, (int(age) - 15) // 5))
