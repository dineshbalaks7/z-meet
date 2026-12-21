from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class MeetingSummary(BaseModel):
    id: UUID
    title: str
    created_at: datetime
    status: Literal["pending", "processing", "completed", "failed"] = "pending"
    language: str | None = None
