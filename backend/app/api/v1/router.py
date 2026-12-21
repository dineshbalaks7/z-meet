from fastapi import APIRouter
from app.api.v1.endpoints import transcription
from app.api.v1.endpoints import health, meetings
from app.api.v1.endpoints import meeting_bot
from app.api.v1.endpoints import meeting_intelligence
from app.api.v1.endpoints import meeting_rag
api_router = APIRouter()
api_router.include_router(meeting_rag.router, prefix="/meeting-rag", tags=["Meeting RAG"])
api_router.include_router(meeting_intelligence.router, prefix="/meeting-intelligence", tags=["Meeting Intelligence"])
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(meetings.router, prefix="/meetings", tags=["Meetings"])
api_router.include_router(
    transcription.router,
    prefix="/transcription",
    tags=["Transcription"]
)
api_router.include_router(
    meeting_bot.router,
    prefix="/meeting-bot",
    tags=["Meeting Bot"]
)
