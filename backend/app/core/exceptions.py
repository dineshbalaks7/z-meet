"""Consistent error envelopes without leaking request bodies or exceptions."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.schemas.common import ApiResponse, ErrorDetail

logger = logging.getLogger(__name__)


class PublicHTTPException(HTTPException):
    """An explicitly sanitized error message that may be shown for 5xx responses."""


def error_response(
    request: Request,
    status_code: int,
    message: str,
    code: str,
    details: list[dict[str, str]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ApiResponse[None](
        success=False,
        message=message,
        error=ErrorDetail(code=code, details=details or []),
        request_id=getattr(request.state, "request_id", None),
    )
    return JSONResponse(status_code=status_code, content=body.model_dump(), headers=headers)


async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "Unhandled error request_id=%s", getattr(request.state, "request_id", None),
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return error_response(request, 500, "An unexpected server error occurred.", "INTERNAL_ERROR")


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
        message = (
            str(exc.detail)
            if exc.status_code < 500 or isinstance(exc, PublicHTTPException)
            else "A server error occurred."
        )
        return error_response(
            request, exc.status_code, message, f"HTTP_{exc.status_code}", headers=exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {"field": ".".join(map(str, item["loc"])), "type": item["type"]}
            for item in exc.errors()
        ]
        return error_response(request, 422, "Request validation failed.", "VALIDATION_ERROR", details)

    app.add_exception_handler(Exception, unexpected_error_handler)
