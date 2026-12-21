from uuid import uuid4

from app.api.v1.endpoints.meeting_rag import get_rag_service
from app.schemas.meeting_rag import AccessScope, IndexJob
from app.schemas.meeting_intelligence import JobStatus
from tests.test_meeting_intelligence import sarvam
from tests.test_rag_retrieval import make_service


def test_routes_health_validation_and_unindexed_question_are_offline(client):
    base = "/api/v1/meeting-rag"
    response = client.get(base + "/health")
    assert response.status_code == 200
    assert response.json()["data"]["live_provider_health_checked"] is False
    assert client.get(base + "/meetings").json()["data"]["meetings"] == []
    assert client.post(base + "/ask", json={"question": ""}).status_code == 422
    assert client.post(base + "/ask", json={"question": "word", "scope": {"organization_id": "forged"}}).status_code == 422
    assert client.post(base + "/ask", content="x" * 65537).status_code == 413
    assert client.post(base + "/ask", json={"question": "What requirements exist?"}).json()["data"]["status"] == "insufficient_evidence"
    assert client.post(base + "/not-a-uuid/index").status_code == 422
    assert client.post(base + f"/{uuid4()}/index").status_code == 404
    preflight = client.options(base + "/any/index", headers={"Origin": "http://localhost:5000", "Access-Control-Request-Method": "DELETE"})
    assert preflight.status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/meeting-rag/ask" in paths
    assert "delete" in paths["/api/v1/meeting-rag/{bot_id}/index"]


def test_index_search_ask_and_delete_endpoints_with_mocked_providers(app, client, tmp_path):
    service, gemini, vectors, groq = make_service(tmp_path)
    app.dependency_overrides[get_rag_service] = lambda: service
    bot_id = str(uuid4())
    service.indexing.transcripts.save(bot_id, sarvam("The dashboard API is due Friday."))
    base = "/api/v1/meeting-rag"
    accepted = client.post(base + f"/{bot_id}/index")
    assert accepted.status_code == 202 and accepted.headers["Location"].endswith("/index-status")
    async def wait():
        task = service.indexing.tasks.get(bot_id)
        if task:
            await task
    client.portal.call(wait)
    assert client.get(base + f"/{bot_id}/index-status").json()["data"]["status"] == "completed"
    assert client.post(base + f"/{bot_id}/index").status_code == 200
    assert client.post(base + "/search", json={"question": "dashboard"}).status_code == 200 and not groq.calls
    answer = client.post(base + "/ask", json={"question": "dashboard"})
    assert answer.status_code == 200 and answer.json()["data"]["citations"]
    assert len(groq.calls) == 1
    assert client.delete(base + f"/{bot_id}/index").status_code == 200
    assert client.get(base + "/meetings").json()["data"]["meetings"] == []
    client.portal.call(service.close)


def test_production_does_not_trust_client_scope_ids(app, client):
    app.state.settings.app_env = "production"
    response = client.post("/api/v1/meeting-rag/ask", json={"question": "secret", "filters": {"organization_id": "org-1", "project_id": "A"}})
    assert response.status_code == 403


def test_restart_recovery_marks_interrupted_indexing_failed(app, client):
    repo = app.state.rag_service.repository
    bot_id = str(uuid4())
    repo.save_job(IndexJob(bot_id=bot_id, status=JobStatus.processing))
    repo.recover()
    assert repo.job(bot_id).status == "failed"
