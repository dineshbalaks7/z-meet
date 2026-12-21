"""Generation is asynchronous; all GET routes read persisted JSON only."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.llm.groq_service import LLMServiceError
from app.schemas.common import ApiResponse
from app.schemas.meeting_intelligence import (
    ActionItem, Decision, IntelligenceJob, JobStatus, MeetingIntelligenceReport,
    MeetingSummary, Requirement, Risk,
)
from app.services.meeting_intelligence_service import MeetingIntelligenceService

router = APIRouter()


def get_intelligence_service(request: Request) -> MeetingIntelligenceService:
    return request.app.state.intelligence_service


Service = Annotated[MeetingIntelligenceService, Depends(get_intelligence_service)]


def envelope(request: Request, data, message: str = "Success"):
    return {"success": True, "message": message, "data": data, "request_id": getattr(request.state, "request_id", None)}


def stored_report(bot_id: UUID, service: MeetingIntelligenceService):
    report = service.repository.report(str(bot_id))
    if report:
        return report
    job = service.repository.job(str(bot_id))
    if job:
        raise HTTPException(409, f"Intelligence report is {job.status}")
    raise HTTPException(404, "No stored intelligence report for this bot")


@router.post("/{bot_id}/generate", response_model=ApiResponse[IntelligenceJob], status_code=202)
async def generate(bot_id: UUID, request: Request, response: Response, service: Service):
    try:
        job, accepted = service.submit(str(bot_id))
    except FileNotFoundError:
        raise HTTPException(404, "No completed transcript for this bot") from None
    except ValueError:
        raise HTTPException(409, "Saved transcript is invalid or not completed") from None
    except LLMServiceError:
        raise HTTPException(503, "Groq intelligence service is not configured") from None
    except OverflowError:
        raise HTTPException(429, "Local intelligence queue is full", headers={"Retry-After": "30"}) from None
    if job.status == JobStatus.completed:
        response.status_code = 200
    response.headers["Location"] = str(request.url_for("intelligence_status", bot_id=bot_id))
    return envelope(request, job, "Processing accepted" if accepted else "Existing job reused")


@router.get("/{bot_id}/status", response_model=ApiResponse[IntelligenceJob], name="intelligence_status")
async def intelligence_status(bot_id: UUID, request: Request, service: Service):
    try:
        return envelope(request, service.status(str(bot_id)))
    except FileNotFoundError:
        raise HTTPException(404, "No transcript or intelligence job for this bot") from None
    except ValueError:
        raise HTTPException(409, "Saved transcript is invalid") from None


@router.get("/{bot_id}", response_model=ApiResponse[MeetingIntelligenceReport])
async def report(bot_id: UUID, request: Request, service: Service):
    return envelope(request, stored_report(bot_id, service))


@router.get("/{bot_id}/summary", response_model=ApiResponse[MeetingSummary])
async def summary(bot_id: UUID, request: Request, service: Service):
    return envelope(request, stored_report(bot_id, service).summary)


@router.get("/{bot_id}/requirements", response_model=ApiResponse[list[Requirement]])
async def requirements(bot_id: UUID, request: Request, service: Service):
    return envelope(request, stored_report(bot_id, service).requirements)


@router.get("/{bot_id}/action-items", response_model=ApiResponse[list[ActionItem]])
async def action_items(bot_id: UUID, request: Request, service: Service):
    return envelope(request, stored_report(bot_id, service).action_items)


@router.get("/{bot_id}/decisions", response_model=ApiResponse[list[Decision]])
async def decisions(bot_id: UUID, request: Request, service: Service):
    return envelope(request, stored_report(bot_id, service).decisions)


@router.get("/{bot_id}/risks", response_model=ApiResponse[list[Risk]])
async def risks(bot_id: UUID, request: Request, service: Service):
    return envelope(request, stored_report(bot_id, service).risks)
