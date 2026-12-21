from fastapi import APIRouter, Request

from app.schemas.common import ApiResponse
from app.schemas.health import HealthStatus

router = APIRouter()


@router.get("/health", response_model=ApiResponse[HealthStatus])
def health_check(request: Request) -> ApiResponse[HealthStatus]:
    """Process liveness only; does not probe databases or external providers."""
    return ApiResponse(
        message="Service is healthy.",
        data=HealthStatus(service=request.app.title, version=request.app.version),
        request_id=request.state.request_id,
    )
