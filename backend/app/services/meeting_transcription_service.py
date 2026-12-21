import asyncio
from app.core.config import get_settings
from app.repositories.meeting_intelligence_repository import TranscriptRepository
from app.services.meeting_metadata_service import MeetingMetadataService

from app.integrations.meeting_baas_service import (
    MeetingBaasService
)

from app.audio.audio_service import AudioService

from app.transcription.sarvam_batch_service import (
    SarvamBatchService
)


class MeetingTranscriptionService:

    def __init__(self):

        self.meeting_service = MeetingBaasService()

        self.audio_service = AudioService()

        self.sarvam_service = SarvamBatchService()

    async def transcribe_meeting(self, bot_id: str):

        # Step 1: Retrieve meeting details
        result = await self.meeting_service.get_bot_details(
            bot_id
        )

        meeting_data = result.get("data", result)
        metadata = MeetingMetadataService(get_settings()).save_provider_details(bot_id, result)

        audio_url = meeting_data.get("audio")

        if not isinstance(audio_url, str) or not audio_url:
            raise ValueError(
                "Meeting audio is not available yet"
            )

        # Step 2: Download meeting audio
        file_path = await self.audio_service.download_audio(
            audio_url=audio_url,
            bot_id=bot_id
        )

        # Step 3: Execute batch transcription
        result = await asyncio.to_thread(
            self.sarvam_service.transcribe,
            file_path
        )

        # Step 4: Return transcription
        completed = {
            "bot_id": bot_id,
            "filename": file_path.name,
            **result
        }
        completed["meeting_metadata"] = metadata
        # Preserve the existing response and original Batch files; add a bot-addressable copy.
        repository = TranscriptRepository(get_settings().transcript_storage_path)
        await asyncio.to_thread(repository.save, bot_id, completed)
        return completed
