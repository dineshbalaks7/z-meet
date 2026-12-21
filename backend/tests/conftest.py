import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture(autouse=True)
def block_live_provider_requests(monkeypatch):
    """All automated tests are offline, including tests added in future."""
    import httpx
    import httpx2
    import requests
    def deny(*args, **kwargs):
        raise AssertionError("Live external HTTP requests are forbidden in automated tests")
    async def deny_async(*args, **kwargs):
        raise AssertionError("Live external HTTP requests are forbidden in automated tests")
    for module in (httpx, httpx2):
        monkeypatch.setattr(module.HTTPTransport, "handle_request", deny)
        monkeypatch.setattr(module.AsyncHTTPTransport, "handle_async_request", deny_async)
    monkeypatch.setattr(requests.sessions.Session, "request", deny)


@pytest.fixture
def app(tmp_path):
    return create_app(
        Settings(
            _env_file=None,
            app_env="test",
            audio_storage_dir=tmp_path / "audio",
            intelligence_storage_dir=tmp_path / "intelligence",
            sarvam_batch_output_dir=tmp_path / "transcripts",
            rag_storage_dir=tmp_path / "rag",
            rag_auto_index_enabled=False,
            gemini_api_key=None,
            cors_origins=["http://localhost:5000"],
            sarvam_api_key=None,
            groq_api_key=None,
            database_url=None,
            qdrant_api_key=None,
        )
    )


@pytest.fixture
def client(app):
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
