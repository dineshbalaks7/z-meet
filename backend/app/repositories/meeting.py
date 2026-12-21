from typing import Protocol
from uuid import UUID

from app.schemas.meeting import MeetingSummary


class MeetingRepository(Protocol):
    def list_meetings(self) -> list[MeetingSummary]: ...

    def get_meeting(self, meeting_id: UUID) -> MeetingSummary | None: ...


class EmptyMeetingRepository:
    """Read-only scaffold adapter. No fake data, persistence, or database dependency."""

    def list_meetings(self) -> list[MeetingSummary]:
        return []

    def get_meeting(self, meeting_id: UUID) -> MeetingSummary | None:
        return None
