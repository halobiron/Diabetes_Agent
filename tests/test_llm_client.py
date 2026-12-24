"""Gemini client setup and fallback; no network calls."""

from types import SimpleNamespace

import pytest

from agents.llm_client import complete, llm_client
from agents.recommender import RecommendationAgent


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ("LLM_MODEL", "GEMINI_API_KEY"):
        monkeypatch.delenv(name, raising=False)


def fake_client(content):
    message = SimpleNamespace(content=content)
    response = SimpleNamespace(choices=[SimpleNamespace(message=message)])
    completions = SimpleNamespace(create=lambda **kwargs: response)
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


def test_gemini_key_endpoint_and_default_model(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    client, model = llm_client()
    assert model == "gemini-3.5-flash-lite"
    assert "generativelanguage.googleapis.com" in str(client.base_url)
    assert client.api_key == "test-key"


def test_no_key_means_no_client_and_model_can_be_overridden(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "some-model")
    assert llm_client() == (None, "some-model")


@pytest.mark.parametrize("content", [None, "", "   "])
def test_empty_answer_raises(content):
    with pytest.raises(ValueError):
        complete(fake_client(content), "m", "prompt")


def test_empty_answer_falls_back_in_the_agent():
    agent = RecommendationAgent()
    agent.client = fake_client(None)
    text = agent.recommend({"age": 50, "bmi": 27, "bp": 130}, "Low")["text"]
    assert "đang dùng nội dung dự phòng" in text
