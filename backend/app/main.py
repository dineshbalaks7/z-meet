import logging
from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.endpoints.health import health_check
from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers, unexpected_error_handler
from app.core.logging import configure_logging
from app.schemas.common import ApiResponse
from app.schemas.health import HealthStatus
from app.services.meeting_intelligence_service import MeetingIntelligenceService
from app.services.meeting_rag_service import MeetingRagService
from app.services.meeting_processing_service import MeetingProcessingService

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        configure_logging(config.log_level)
        config.audio_storage_path.mkdir(parents=True, exist_ok=True)
        application.state.intelligence_service.start()
        application.state.rag_service.indexing.start()
        application.state.processing_service.start()
        logger.info("Z-Meet API started environment=%s", config.app_env)
        try:
            yield
        finally:
            await application.state.processing_service.close()
            await application.state.intelligence_service.close()
            await application.state.rag_service.close()
        logger.info("Z-Meet API stopped")

    application = FastAPI(
        title=config.app_name,
        description="Z-Meet meeting bots, transcription, structured intelligence and evidence-based historical meeting RAG.",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.settings = config
    application.state.intelligence_service = MeetingIntelligenceService(config)
    application.state.rag_service = MeetingRagService(config)
    application.state.processing_service = MeetingProcessingService(config, application.state.intelligence_service, application.state.rag_service)
    if config.rag_auto_index_enabled:
        application.state.intelligence_service.on_completed = lambda bot_id: application.state.rag_service.indexing.submit(bot_id, application.state.rag_service.local_scope())
    register_exception_handlers(application)

    @application.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = str(uuid4())
        if request.url.path.startswith("/api/v1/meeting-rag") and request.method in ("POST", "DELETE"):
            # Enforce actual streamed bytes as well as Content-Length. Never buffer
            # unbounded input or log question bodies. FastAPI reuses Request's cache.
            body = bytearray()
            async for part in request.stream():
                if len(body) + len(part) > 65536:
                    from app.core.exceptions import error_response
                    return error_response(request, 413, "RAG request exceeds 64 KiB.", "REQUEST_TOO_LARGE")
                body.extend(part)
            request._body = bytes(body)
        started = perf_counter()
        # Catch here so unexpected errors also pass through the outer CORS layer.
        try:
            response = await call_next(request)
        except Exception as exc:
            response = await unexpected_error_handler(request, exc)
        response.headers["X-Request-ID"] = request.state.request_id
        logger.info(
            "request_id=%s method=%s status=%s duration_ms=%.2f",
            request.state.request_id, request.method, response.status_code,
            (perf_counter() - started) * 1000,
        )
        return response

    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(dict.fromkeys([
            *config.cors_origins,
            "https://z-meet-sable.vercel.app",
        ])),
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Accept", "Content-Type"],
        expose_headers=["X-Request-ID"],
    )
    application.include_router(api_router, prefix="/api/v1")
    application.add_api_route(
        "/health", health_check, response_model=ApiResponse[HealthStatus],
        tags=["Health"], include_in_schema=False,
    )
    return application


app = create_app()
