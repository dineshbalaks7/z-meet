from pydantic import BaseModel


class TranscriptionResponse(BaseModel):

    filename: str

    transcript: str

    language_code: str | None = None

    processing_time: float

    status: str = "success"