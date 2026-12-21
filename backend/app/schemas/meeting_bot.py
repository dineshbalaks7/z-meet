from pydantic import BaseModel, Field, HttpUrl, field_validator


class JoinMeetingRequest(BaseModel):

    meeting_url: HttpUrl
    auto_process: bool = True
    title: str | None = Field(default=None, max_length=500)

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title(cls, value):
        if isinstance(value, str):
            return value.strip() or None
        return value
