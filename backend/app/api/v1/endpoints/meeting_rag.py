"""Meeting RAG endpoints. Server-side scope is independent from request filters."""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from app.embeddings.gemini_embedding_service import EmbeddingError
from app.core.exceptions import PublicHTTPException
from app.llm.groq_service import LLMServiceError
from app.rag.vector_store import VectorStoreError
from app.schemas.common import ApiResponse
from app.schemas.meeting_rag import AccessScope, AskRequest, IndexJob, IndexRequest, RagAnswer, RagFilters, SearchRequest, SearchResponse
from app.services.meeting_rag_service import MeetingRagService

router = APIRouter()
logger = logging.getLogger(__name__)


def get_rag_service(request: Request) -> MeetingRagService:
    return request.app.state.rag_service


Service = Annotated[MeetingRagService, Depends(get_rag_service)]


def get_scope(request: Request, service: Service) -> AccessScope:
    trusted = getattr(request.state, "rag_access_scope", None)
    if isinstance(trusted, AccessScope):
        return trusted
    if request.app.state.settings.app_env == "production":
        raise HTTPException(403, "RAG requires trusted server-side authentication in production")
    return service.local_scope()


Scope = Annotated[AccessScope, Depends(get_scope)]


def envelope(request, data):
    return {"success": True, "message": "Success", "data": data, "request_id": getattr(request.state, "request_id", None)}


def api_error(error):
    if isinstance(error, (EmbeddingError, VectorStoreError, LLMServiceError)):
        # These adapters produce sanitized messages; never expose raw SDK errors.
        logger.warning("RAG provider failure category=%s reason=%s", type(error).__name__, str(error))
        return PublicHTTPException(503, str(error))
    if isinstance(error, PermissionError):
        return HTTPException(403, "Meeting or filters are outside the authorized scope")
    if isinstance(error, FileNotFoundError):
        return HTTPException(404, "No completed transcript or indexed knowledge for this meeting")
    if isinstance(error, OverflowError):
        return HTTPException(429, "Local indexing queue is busy", headers={"Retry-After": "30"})
    if isinstance(error, ValueError):
        return HTTPException(409, "Meeting source or stored knowledge is invalid")
    return HTTPException(503, "RAG provider is unavailable; check configuration, model availability and quota")


KNOWN_ERRORS = (PermissionError, FileNotFoundError, OverflowError, ValueError, EmbeddingError, VectorStoreError, LLMServiceError)


@router.get("/health", response_model=ApiResponse[dict])
async def health(request: Request, service: Service, scope: Scope):
    # Local configuration report only: no embedding, LLM or cloud request.
    return envelope(request, service.health())


@router.post("/ask", response_model=ApiResponse[RagAnswer])
async def ask(body: AskRequest, request: Request, service: Service, scope: Scope):
    try:
        return envelope(request, await service.run(body, scope, "ask"))
    except KNOWN_ERRORS as error:
        raise api_error(error) from None


@router.post("/search", response_model=ApiResponse[SearchResponse])
async def search(body: SearchRequest, request: Request, service: Service, scope: Scope):
    try:
        return envelope(request, await service.run(body, scope, "search"))
    except KNOWN_ERRORS as error:
        raise api_error(error) from None


@router.get("/meetings", response_model=ApiResponse[dict])
async def meetings(request: Request, service: Service, scope: Scope, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100), project_id: str | None = Query(None, max_length=200)):
    try:
        entries = service.repository.meetings(scope, RagFilters(project_id=project_id), offset, limit + 1)
        has_more = len(entries) > limit
        return envelope(request, {"meetings": entries[:limit], "next_offset": offset + limit if has_more else None})
    except KNOWN_ERRORS as error:
        raise api_error(error) from None


@router.post("/{bot_id}/index", response_model=ApiResponse[IndexJob], status_code=202)
async def index(bot_id: UUID, request: Request, response: Response, service: Service, scope: Scope, body: IndexRequest | None = None):
    try:
        job, accepted = service.indexing.submit(str(bot_id), scope, force=body.force if body else False)
        if job.status == "completed":
            response.status_code = 200
        response.headers["Location"] = str(request.url_for("rag_index_status", bot_id=bot_id))
        return envelope(request, job)
    except KNOWN_ERRORS as error:
        raise api_error(error) from None


@router.get("/{bot_id}/index-status", response_model=ApiResponse[IndexJob], name="rag_index_status")
async def index_status(bot_id: UUID, request: Request, service: Service, scope: Scope):
    try:
        return envelope(request, service.indexing.status(str(bot_id), scope))
    except KNOWN_ERRORS as error:
        raise api_error(error) from None


@router.delete("/{bot_id}/index", response_model=ApiResponse[dict])
async def delete(bot_id: UUID, request: Request, service: Service, scope: Scope):
    try:
        await service.indexing.delete(str(bot_id), scope)
        return envelope(request, {"bot_id": str(bot_id), "deleted": True, "source_transcript_and_report_preserved": True})
    except KNOWN_ERRORS as error:
        raise api_error(error) from None
