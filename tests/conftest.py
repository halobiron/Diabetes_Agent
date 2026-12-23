import os
import sys
import tempfile
from pathlib import Path

import pytest
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# `main` and `api.app` read these once, on import, and some test files import them while pytest is
# still collecting. Set here, before any of that, so no test can write to the real patient history.
_data_dir = tempfile.TemporaryDirectory(prefix="healthcare-tests-", ignore_cleanup_errors=True)
os.environ["CHROMA_PATH"] = str(Path(_data_dir.name) / "chroma")
os.environ["LOG_DIR"] = str(Path(_data_dir.name) / "logs")


@pytest.fixture(scope="session")
def knowledge_graph():
    from core.config import get_settings
    from tools.neo4j_kb import KnowledgeGraph, create_driver

    load_dotenv(PROJECT_ROOT / ".env")
    settings = get_settings()
    with create_driver(settings) as driver:
        graph = KnowledgeGraph(driver, settings.neo4j_database)
        graph.export_kb()
        yield graph


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    """Tests check the deterministic fallback texts; never call the real (paid) LLM API."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
