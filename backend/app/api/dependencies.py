from app.repositories.meeting import EmptyMeetingRepository
from app.services.meeting_service import MeetingService


def get_meeting_service() -> MeetingService:
    """Replace this adapter with a persistent repository when persistence is added."""
    return MeetingService(repository=EmptyMeetingRepository())
