"""Small independent guarantees: history wording, failed safety check, service status."""

from concurrent.futures import Future
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import api.app as api
from agents.orchestrator import Orchestrator
from memory.store import MemoryAgent


@pytest.mark.parametrize(
    "key, old, new, expected",
    [
        ("bp", 150, 130, "better"),
        ("bp", 150, 50, "worse"),  # past the normal range is not an improvement
        ("bp", 150, 80, "worse"),
        ("bp", 80, 100, "better"),
        ("bp", 80, 150, "worse"),
        ("bp", 115, 100, "neutral"),
        ("bp", 130, 160, "worse"),
        ("bmi", 27, 17, "worse"),
        ("bmi", 40, 18, "worse"),
        ("bmi", 30, 27, "better"),
        ("bmi", 17, 20, "better"),
        ("bmi", 17, 30, "worse"),
        ("bmi", 22, 20, "neutral"),
        ("bmi", 24, 20, "better"),
        ("general_health", 4, 2, "better"),
        ("mental_health_days", 0, 10, "worse"),
        ("age", 50, 51, "neutral"),
    ],
)
def test_direction_of_a_change(key, old, new, expected):
    assert MemoryAgent._direction(key, None, 0, old, new) == expected


@pytest.mark.parametrize(
    "bp, escalation, effective_risk",
    [
        (185, "urgent_clinician_review", "High"),
        (165, "prompt_clinician_followup", "High"),
        (120, "prompt_clinician_followup", "Low"),
        (60, "urgent_clinician_review", "Low"),
    ],
)
def test_failed_safety_check_keeps_the_urgency_of_the_measurement(bp, escalation, effective_risk):
    safety = Orchestrator._unchecked_safety({"bp": bp, "age": 50}, "Low")
    assert (safety["escalation"], safety["effective_risk"]) == (escalation, effective_risk)
    assert "Không kiểm tra được" in safety["alerts"][-1]
    assert safety["confidence_label"] == "Low"


def _future(result=None, error=None):
    future = Future()
    future.set_exception(error) if error else future.set_result(result)
    return future


def _agent(ping):
    kb = SimpleNamespace(ping=ping, graph=ping, relations_with_evidence=lambda *a, **k: ping())
    return SimpleNamespace(retriever=SimpleNamespace(kb=kb))


def _down():
    raise ConnectionError("bolt://secret-host:7687 refused")


@pytest.mark.parametrize(
    "future, status",
    [
        (Future(), "starting"),
        (_future(error=ConnectionError("bolt://secret-host:7687")), "unavailable"),
        (_future(_agent(_down)), "degraded"),
        (_future(_agent(lambda: None)), "ok"),
    ],
)
def test_health_tells_the_truth_and_stays_200(monkeypatch, future, status):
    monkeypatch.setattr(api, "_agent_future", future)
    client = TestClient(api.app)  # no lifespan: nothing is started
    for path in ("/health", "/v1/health"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.json()["status"] == status
        assert "secret-host" not in response.text


def test_503_does_not_expose_internal_errors(monkeypatch):
    monkeypatch.setattr(api, "settings", SimpleNamespace(require_api_token=False))
    client = TestClient(api.app)
    monkeypatch.setattr(api, "_agent_future", _future(_agent(_down)))
    responses = [client.get("/v1/kb"), client.get("/v1/kb/entities/x")]
    monkeypatch.setattr(api, "_agent_future", _future(error=ConnectionError("bolt://secret-host")))
    monkeypatch.setattr(api, "_agent_failed_at", api.time.monotonic())
    responses.append(client.get("/v1/kb"))
    for response in responses:
        assert response.status_code == 503
        assert "secret-host" not in response.text


def test_failed_start_is_retried_after_a_pause(monkeypatch):
    agent = _agent(lambda: None)
    failed = _future(error=ConnectionError("Neo4j not up yet"))
    monkeypatch.setattr(api, "build_agent", lambda: agent)
    monkeypatch.setattr(api, "_agent_future", failed)
    monkeypatch.setattr(api, "_agent_failed_at", api.time.monotonic())
    assert api._start_agent_initialization() is failed  # too soon: fail fast
    monkeypatch.setattr(api, "_agent_failed_at", api.time.monotonic() - api.AGENT_RETRY_SECONDS - 1)
    assert api._get_agent() is agent
