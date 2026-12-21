import time
import logging

from pathlib import Path

from fastapi import APIRouter, UploadFile, File, HTTPException

from app.transcription.sarvam_service import SarvamService
from app.schemas.transcription import TranscriptionResponse


router = APIRouter()

logger = logging.getLogger(__name__)


ALLOWED_EXTENSIONS = {
    ".wav",
    ".mp3",
    ".m4a",
    ".ogg",
    ".flac"
}

MAX_FILE_SIZE = 10 * 1024 * 1024


@router.post(
    "/transcribe",
    response_model=TranscriptionResponse
)
def transcribe_audio(
    file: UploadFile = File(...)
):

    start_time = time.perf_counter()

    filename = file.filename or "audio"

    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported audio format"
        )

    if file.size == 0:
        raise HTTPException(
            status_code=400,
            detail="Audio file is empty"
        )

    if file.size is not None and file.size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Audio file exceeds 10 MB"
        )

    try:

        sarvam_service = SarvamService()

        result = sarvam_service.transcribe(
            audio_file=file.file,
            filename=filename,
            content_type=file.content_type or "application/octet-stream"
        )

        processing_time = round(
            time.perf_counter() - start_time,
            2
        )

        return TranscriptionResponse(
            filename=filename,
            transcript=result["transcript"],
            language_code=result.get("language_code"),
            processing_time=processing_time
        )

    except Exception:

        logger.exception("Audio transcription failed")

        raise HTTPException(
            status_code=502,
            detail="Audio transcription failed"
        )

    finally:

        file.file.close()