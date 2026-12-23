"""Input that cannot be real, or that the models never saw, is refused with a readable reason."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import api.app as api
from api.app import LIMITS, PatientRequest

VALID = {"age": 45, "height_cm": 165, "weight_kg": 70, "bp": 120}


@pytest.fixture(scope="module")
def client():
    return TestClient(api.app, raise_server_exceptions=False)  # no startup: nothing is scored


@pytest.mark.parametrize(
    "change,words",
    [
        ({"age": 5}, "18"),
        ({"age": 17}, "18"),
        ({"bp": 0}, "115"),
        ({"bp": 39}, "115"),
        ({"bp": 261}, "115"),
        ({"height_cm": 50}, "Chiều cao"),
        ({"weight_kg": 5}, "Cân nặng"),
        ({"height_cm": 100, "weight_kg": 300}, "BMI 300.0"),
        ({"height_cm": 250, "weight_kg": 40}, "BMI 6.4"),
        ({"bmi": 40}, "không khớp"),
        ({"height_cm": None, "bmi": 5}, "BMI"),
    ],
)
def test_impossible_input_is_refused_with_its_reason(client, change, words):
    response = client.post("/v1/predict", json={**VALID, **change})
    assert response.status_code == 422
    error = response.json()["detail"][0]
    assert words in error["msg"] and not error["msg"].startswith("Value error")


@pytest.mark.parametrize("name", ["bmi", "height_cm", "weight_kg", "age", "bp"])
@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity", "1e999"])
def test_non_finite_numbers_are_a_422_not_a_crash(client, name, value):
    body = '{"age": 45, "bp": 120, "bmi": 27, "height_cm": 165, "weight_kg": 73.5}'
    known = {"age": "45", "bp": "120", "bmi": "27", "height_cm": "165", "weight_kg": "73.5"}
    body = body.replace(f'"{name}": {known[name]}', f'"{name}": {value}')
    assert value in body
    response = client.post(
        "/v1/predict", content=body, headers={"content-type": "application/json"}
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == name


def test_refused_values_are_not_echoed(client):
    text = client.post("/v1/predict", json={**VALID, "bp": 987}).text
    assert "987" not in text


@pytest.mark.parametrize("name", LIMITS)
def test_the_limits_themselves_are_accepted(name):
    for edge in LIMITS[name][:2]:
        request = PatientRequest.model_validate({"age": 45, "bp": 120, "bmi": 27, name: edge})
        assert getattr(request, name) == edge


@pytest.mark.parametrize("sent,kept", [("Male", "male"), (" FEMALE ", "female"), ("M", "m")])
def test_sex_ignores_case(sent, kept):
    assert PatientRequest.model_validate({**VALID, "sex": sent}).sex == kept


def test_matching_bmi_is_accepted_and_unknown_sex_is_not():
    assert PatientRequest.model_validate({**VALID, "bmi": 25.7}).bmi == 25.7
    with pytest.raises(ValidationError):
        PatientRequest.model_validate({**VALID, "sex": "other"})
