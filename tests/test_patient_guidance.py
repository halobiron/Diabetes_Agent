import pytest

from tools.explainability import evidence_trail
from tools.patient_guidance import measurement_scales


def patient(**changes):
    return {"age": 45, "bmi": 24.9, "bp": 120, **changes}


@pytest.mark.parametrize(
    "value,expected",
    [
        (18.49, "Thiếu cân"),
        (18.5, "Bình thường"),
        (22.9, "Bình thường"),
        (23, "Thừa cân"),
        (25, "Béo phì độ I"),
        (30, "Béo phì độ II"),
    ],
)
def test_bmi_boundary_membership(value, expected):
    assert measurement_scales(patient(bmi=value))[0]["status"] == expected


@pytest.mark.parametrize(
    "value,expected",
    [
        (119, "Tâm thu dưới 120"),
        (120, "Tâm thu 120–129"),
        (140, "Tâm thu 140–179"),
        (180, "Tâm thu từ 180"),
    ],
)
def test_bp_boundary_membership(value, expected):
    assert measurement_scales(patient(bp=value))[1]["status"] == expected


def test_only_bmi_and_blood_pressure_are_displayed():
    assert [scale["key"] for scale in measurement_scales(patient())] == ["bmi", "bp"]


def test_missing_measurement_is_not_plotted():
    scale = measurement_scales(patient(bp=None))[1]
    assert scale["value"] is None
    assert scale["status"] == "Chưa có số đo"


def test_adult_bmi_bands_start_at_20():
    assert measurement_scales(patient(age=19))[0]["bands"] == []


def test_evidence_trail_links_drivers_to_their_own_passages_only():
    features = {
        "features": [
            {"feature": "BMI", "value": 31.0, "impact": 0.4},
            {"feature": "Smoker", "value": 0.0, "impact": 0.3, "defaulted": True},
            {"feature": "GenHlth", "value": 3.0, "impact": 0.2},
            {"feature": "PhysActivity", "value": 1.0, "impact": -0.1},
        ]
    }
    passages = [
        {"evidence_id": "a", "text": "t", "factors": ["BMI"], "relevance": 0.6},
        {"evidence_id": "b", "text": "u", "factors": ["Smoker"], "relevance": 0.5},
    ]
    trail = evidence_trail(features, passages)

    assert [item["feature"] for item in trail] == ["BMI", "GenHlth"]  # defaulted/lowering skipped
    assert [p["evidence_id"] for p in trail[0]["evidence"]] == ["a"]
    assert trail[1]["evidence"] == []
