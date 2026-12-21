from uuid import UUID

from app.repositories.meeting import MeetingRepository
from app.schemas.meeting import MeetingSummary


class MeetingService:
    def __init__(self, repository: MeetingRepository) -> None:
        self.repository = repository

    def list_meetings(self) -> list[MeetingSummary]:
        return self.repository.list_meetings()

    def get_meeting(self, meeting_id: UUID) -> MeetingSummary | None:
        return self.repository.get_meeting(meeting_id)
