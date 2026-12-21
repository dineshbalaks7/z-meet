from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.dependencies import get_meeting_service
from app.schemas.common import ApiResponse
from app.schemas.meeting import MeetingSummary
from app.services.meeting_service import MeetingService

router = APIRouter()
MeetingServiceDep = Annotated[MeetingService, Depends(get_meeting_service)]
ERROR_RESPONSES = {
    404: {"model": ApiResponse[None]},
    422: {"model": ApiResponse[None]},
}


@router.get("", response_model=ApiResponse[list[MeetingSummary]])
def list_meetings(request: Request, service: MeetingServiceDep) -> ApiResponse[list[MeetingSummary]]:
    return ApiResponse(
        data=service.list_meetings(),
        message="Meeting storage is not configured; returning an empty collection.",
        request_id=request.state.request_id,
    )


@router.get("/{meeting_id}", response_model=ApiResponse[MeetingSummary], responses=ERROR_RESPONSES)
def get_meeting(
    meeting_id: UUID, request: Request, service: MeetingServiceDep
) -> ApiResponse[MeetingSummary]:
    meeting = service.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found.")
    return ApiResponse(data=meeting, request_id=request.state.request_id)
