"""The one place that calls the LLM (Gemini) for the explanation and recommendation text."""

import logging
import os

from openai import OpenAI

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.5-flash-lite"
# Gemini's OpenAI-compatible endpoint, so the `openai` package is only the HTTP client here.
BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
TIMEOUT_SECONDS = 30


def llm_client():
    """Return (client, model); client is None without GEMINI_API_KEY."""
    model = os.getenv("LLM_MODEL") or DEFAULT_MODEL
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return None, model
    return OpenAI(api_key=key, base_url=BASE_URL, timeout=TIMEOUT_SECONDS), model


def complete(client, model, prompt):
    """One-prompt completion. Raises on failure or an empty answer so callers fall back."""
    try:
        response = client.chat.completions.create(
            model=model, messages=[{"role": "user", "content": prompt}]
        )
        text = response.choices[0].message.content
        if not text or not text.strip():
            raise ValueError("LLM trả về nội dung rỗng.")
    except Exception as exc:
        # The caller shows fallback text; without this line an expired key goes unnoticed.
        logger.warning("LLM %s failed: %s: %s", model, type(exc).__name__, exc)
        raise
    return text
