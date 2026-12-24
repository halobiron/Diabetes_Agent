"""Which measured interventions of the knowledge graph fit one patient.

The interventions, their wording and the published reductions are KB data. This module only
walks from the patient's answers to the risk factors, and from those to the interventions.
"""

import re

from models.risk_model import RiskModel
from tools.patient_guidance import OVERWEIGHT_BMI

# Answer that means the risk factor is present; for these three the risk is not having the habit.
HEALTHY_HABITS = ("PhysActivity", "Fruits", "Veggies")
WEIGHT_SHARE = re.compile(r"(\d+)% cân nặng")


def has_factor(patient, feature):
    """True / False when the patient's data says so, None when it was not answered."""
    if feature in patient.get("defaulted_fields", []):
        return None
    if feature == "BMI":
        bmi = patient.get("bmi")
        return None if bmi is None else bmi >= OVERWEIGHT_BMI
    value = patient.get("high_bp" if feature == "HighBP" else RiskModel.FEATURE_KEYS.get(feature))
    if value not in (0, 1):
        return None
    return bool(value) != (feature in HEALTHY_HABITS)


def _with_kilos(text, weight):
    """Say how many kilos a share of body weight is for this person."""
    if not weight:
        return text
    return WEIGHT_SHARE.sub(
        lambda match: f"{match[0]} (khoảng {weight * int(match[1]) / 100:.0f} kg)", text
    )


def measures_for(interventions, patient):
    """Interventions with a published effect that fit the patient, largest reduction first.

    An intervention fits when the patient reported a factor it improves. One that includes
    smaller ones fits when a part does and the patient is not already doing another part.
    """
    by_id = {item["id"]: item for item in interventions}

    def fits(item):
        if item["includes"]:
            parts = [fits(by_id[part]) for part in item["includes"]]
            return True in parts and False not in parts
        states = [has_factor(patient, feature) for feature in item["factors"]]
        return True if True in states else False if False in states else None

    chosen = [item for item in interventions if item["effect"] and fits(item)]
    chosen.sort(key=lambda item: item["effect"]["percent"], reverse=True)
    return [
        {**item, "action": _with_kilos(item["action"], patient.get("weight_kg"))} for item in chosen
    ]
