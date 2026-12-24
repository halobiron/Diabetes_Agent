from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def client(knowledge_graph):
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("GEMINI_API_KEY", "")
        patch.setenv("REQUIRE_API_TOKEN", "false")
        patch.setenv("MODEL_ARTIFACT_PATH", str(PROJECT_ROOT / "artifacts/risk_model.joblib"))
        import main
        from agents.retriever import CHAT_MIN_RELEVANCE, RetrievalAgent
        from tools.semantic_embeddings import SemanticEmbeddingModel

        patch.setattr(
            main.RetrievalAgent,
            "from_settings",
            lambda settings: RetrievalAgent(
                knowledge_graph,
                SemanticEmbeddingModel(),
                ask_min_relevance=CHAT_MIN_RELEVANCE,
            ),
        )
        from api.app import app

        with TestClient(app) as test_client:
            yield test_client


def test_health_endpoint(client):
    from api.app import _get_agent

    _get_agent()  # reported as "starting" until the agent is ready
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_a_later_answer_feeds_the_model(client):
    profile = {"age": 60, "bmi": 33, "bp": 150}
    before = client.post("/v1/predict", json=profile).json()
    assert [scale["key"] for scale in before["measurement_scales"]] == ["bmi", "bp"]

    answered = client.post("/v1/predict", json={**profile, "family_history": True}).json()
    assert answered["probability"] != before["probability"]


def test_fields_outside_the_request_schema_do_not_change_the_prediction(client):
    """They are refused by name: a dropped `glucose: 300` or a typo would look like it counted."""
    profile = {"age": 45, "bmi": 27, "bp": 120}
    for extra in ({"glucose": 300}, {"smokr": True}):
        response = client.post("/v1/predict", json={**profile, **extra})
        assert response.status_code == 422
        assert next(iter(extra)) in response.json()["detail"][0]["msg"]


def test_dangerous_measurement_is_urgent(client):
    body = client.post("/v1/predict", json={"age": 45, "bmi": 27, "bp": 190}).json()
    assert body["safety"]["escalation"] == "urgent_clinician_review"


def test_v1_health_endpoint(client):
    from api.app import _get_agent

    _get_agent()
    response = client.get("/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == "v1"


def test_predict_summary_contains_safety(client):
    payload = {
        "age": 58,
        "height_cm": 168,
        "weight_kg": 92,
        "bp": 172,
    }
    response = client.post("/v1/predict/summary", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["risk"] in {"Low", "Medium", "High"}
    assert 0 <= body["probability"] <= 1
    assert body["confidence"] in {"Low", "Medium", "High"}
    assert body["escalation"] in {
        "routine_followup",
        "prompt_clinician_followup",
        "urgent_clinician_review",
    }


def test_predict_summary_v1_contains_request_id(client):
    payload = {
        "age": 42,
        "height_cm": 172,
        "weight_kg": 79,
        "bp": 130,
    }
    response = client.post("/v1/predict/summary", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["request_id"], str)
    assert len(body["request_id"]) > 8


@pytest.mark.parametrize(
    "measurements, expected_bmi",
    [
        ({"bmi": 30, "height_cm": None, "weight_kg": None}, 30),
        ({"height_cm": 170, "weight_kg": 80}, 27.7),
    ],
)
def test_predict_accepts_body_measurements(client, measurements, expected_bmi):
    response = client.post("/v1/predict", json={"age": 52, "bp": 140, **measurements})

    assert response.status_code == 200
    assert response.json()["patient"]["bmi"] == expected_bmi


@pytest.mark.parametrize("measurements", [{}, {"height_cm": 170}, {"weight_kg": 80}])
def test_predict_requires_bmi_or_height_and_weight(client, measurements):
    response = client.post("/v1/predict", json={"age": 52, "bp": 140, **measurements})

    assert response.status_code == 422
    assert any(
        "Cần cung cấp BMI hoặc cả chiều cao và cân nặng." in error["msg"]
        for error in response.json()["detail"]
    )


def test_predict_rejects_zero_bmi(client):
    response = client.post("/v1/predict", json={"age": 52, "bp": 140, "bmi": 0})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == "bmi"


def test_predict_returns_probability_label_and_model_version(client):
    response = client.post(
        "/v1/predict",
        json={"age": 52, "bp": 140, "height_cm": 170, "weight_kg": 80},
    )
    assert response.status_code == 200
    prediction = response.json()["prediction"]
    assert 0 <= prediction["probability"] <= 1
    assert prediction["label"] in {0, 1, None}  # None: legacy model without a threshold
    assert prediction["risk_level"] in {"Low", "Medium", "High"}
    assert prediction["model_version"]


def test_evidence_trail_is_returned_with_citations(client):
    body = client.post(
        "/v1/predict",
        json={
            "age": 45,
            "height_cm": 170,
            "weight_kg": 95,
            "bp": 145,
            "smoker": True,
        },
    ).json()

    assert body["evidence_trail"] and all("evidence" in item for item in body["evidence_trail"])


def test_actions_come_from_the_kb_with_their_reduction_and_source(client):
    profile = {"age": 45, "height_cm": 170, "weight_kg": 95, "bp": 145, "smoker": True}
    actions = client.post("/v1/predict", json=profile).json()["actions"]
    measures = [a for a in actions if a["kind"] == "measure"]
    assert [a["id"] for a in measures] == [
        "lifestyle_program",
        "smoking_cessation",
        "weight_loss",
        "bp_control",
    ]
    assert all(a["effect"]["percent"] and a["effect"]["citation"]["url"] for a in measures)
    assert sum("thuốc lá" in a["text"] for a in actions) == 1

    urgent = client.post("/v1/predict", json={**profile, "bp": 190}).json()["actions"]
    assert urgent[0]["kind"] == "safety" and all(a["effect"] is None for a in urgent)


def test_sudden_weight_loss_is_told_to_test_not_to_lose_weight(client):
    from models.symptoms import SYMPTOM_FIELDS

    symptoms = {name: name == "sudden_weight_loss" for name in SYMPTOM_FIELDS}
    profile = {"age": 45, "height_cm": 165, "weight_kg": 80, "bp": 118}
    body = client.post(
        "/v1/predict", json={**profile, "screening_mode": "symptoms", "symptoms": symptoms}
    ).json()
    assert "xét nghiệm đường huyết" in body["actions"][0]["text"]
    assert not any("Giảm" in a["text"] or a["effect"] for a in body["actions"])


def test_declined_questions_are_kept_with_the_profile_and_unknown_fields_are_rejected(client):
    profile = {"age": 55, "bmi": 32, "bp": 145}
    body = client.post("/v1/predict", json={**profile, "skipped_fields": ["smoker"]}).json()
    assert body["patient"]["skipped_fields"] == ["smoker"]
    assert (
        client.post("/v1/predict", json={**profile, "skipped_fields": ["age"]}).status_code == 422
    )


def test_grouped_followup_accepts_multiple_answers_and_skips_remaining_in_one_request(client):
    from api.app import ASKABLE_FIELDS

    profile = {"age": 45, "bmi": 28.5, "bp": 130}
    before = client.post("/v1/predict", json=profile).json()
    skipped = [field for field in ASKABLE_FIELDS if field not in {"high_chol", "smoker"}]
    response = client.post(
        "/v1/predict",
        json={**profile, "high_chol": True, "smoker": False, "skipped_fields": skipped},
    )
    assert response.status_code == 200
    after = response.json()
    assert after["patient"]["high_chol"] == 1
    assert after["patient"]["smoker"] == 0
    assert "HighChol" not in after["safety"]["defaulted_fields"]
    assert "Smoker" not in after["safety"]["defaulted_fields"]
    assert after["safety"]["confidence_score"] > before["safety"]["confidence_score"]
    assert after["patient"]["skipped_fields"] == skipped


def test_family_history_reaches_the_model_the_explanation_and_the_evidence(client):
    profile = {"age": 45, "bmi": 28.5, "bp": 130}
    blank = client.post("/v1/predict", json=profile).json()
    assert blank["model"]["adjustment"]["source"].startswith("NHANES")

    answered = client.post("/v1/predict", json={**profile, "family_history": True}).json()
    assert answered["probability"] > blank["probability"]
    trail = {item["feature"]: item["evidence"] for item in answered["evidence_trail"]}
    assert trail["FamilyHistory"]


def test_chat_returns_cited_answer_and_trace(client):
    response = client.post(
        "/v1/chat", json={"question": "Triệu chứng sớm của đái tháo đường là gì?"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["citations"] and body["trace"]["passages_in_index"] > 0


def test_chat_rejects_empty_question(client):
    assert client.post("/v1/chat", json={"question": ""}).status_code == 422


def test_kb_overview_and_entity_detail(client):
    body = client.get("/v1/kb").json()
    assert body["entities"] and body["relations"] and body["evidence_count"] > 0

    entity_id = body["relations"][0]["from"]
    detail = client.get(f"/v1/kb/entities/{entity_id}")
    assert detail.status_code == 200
    assert detail.json()["relations"]
