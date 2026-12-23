"""Editable patient inputs, including migration of previously stored prepared profiles."""

from secrets import choice

from models.risk_model import RiskModel

ID_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def generate_patient_id():
    return "HS-" + "".join(choice(ID_ALPHABET) for _ in range(10))


def editable_inputs(patient):
    """Return only request fields. Imputed model defaults must remain unknown in the form."""
    unknown = set(patient.get("defaulted_fields", []))
    result = {key: patient.get(key) for key in ("age", "height_cm", "weight_kg", "bmi", "bp")}
    for key, feature in RiskModel.BINARY_FIELDS.items():
        value = patient.get(key, patient.get(feature))
        result[key] = (
            None if feature in unknown or value is None else value in (True, 1, "1", "true")
        )
    for key, (feature, alias, _lowest) in RiskModel.NUMBER_FIELDS.items():
        result[key] = None if feature in unknown else patient.get(key, patient.get(alias))
    sex = patient.get("sex", patient.get("Sex"))
    result["sex"] = (
        None
        if "Sex" in unknown or sex is None
        else "male"
        if sex in (1, "1", "male", "M", "m")
        else "female"
    )
    result["skipped_fields"] = list(patient.get("skipped_fields") or [])
    if patient.get("symptoms") is not None:
        result["symptoms"] = dict(patient["symptoms"])
        result["screening_mode"] = patient.get("screening_mode", "lifestyle")
    return result
