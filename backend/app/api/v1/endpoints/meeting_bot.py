import logging
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Request

from app.integrations.meeting_baas_service import MeetingBaasService
from app.audio.audio_service import AudioService
from app.schemas.meeting_bot import JoinMeetingRequest
from app.api.v1.endpoints.meeting_rag import Scope, api_error, KNOWN_ERRORS
from app.services.meeting_metadata_service import MeetingMetadataService

router = APIRouter()

logger = logging.getLogger(__name__)


# 1. Join Meeting
@router.post("/join")
async def join_meeting(request: JoinMeetingRequest, http_request: Request, scope: Scope):

    try:

        service = MeetingBaasService()

        result = await service.join_meeting(
            meeting_url=str(request.meeting_url)
        )

        if isinstance(result, dict):
            from app.services.meeting_processing_service import unwrap
            data = unwrap(result)
            candidate = data.get("bot_id") or data.get("id")
            try:
                bot_id = str(UUID(str(candidate)))
                if request.title:
                    MeetingMetadataService(http_request.app.state.settings).save_user_title(bot_id, request.title)
                if request.auto_process:
                    job = http_request.app.state.processing_service.submit(bot_id, scope)
                    result["automatic_processing"] = job.public()
            except Exception:
                # The bot already exists. Never turn a scheduling failure into a
                # failed join response that might cause a duplicate bot request.
                result["automatic_processing_error"] = "Bot requested, but automatic processing could not be scheduled. Enable it from the meeting page."
                logger.warning("Automatic processing registration failed after bot creation")

        return {
            "success": True,
            "message": "Meeting bot requested successfully",
            "data": result
        }

    except httpx.HTTPStatusError as exc:

        logger.error(
            "Meeting BaaS error: %s",
            exc.response.status_code
        )

        raise HTTPException(
            status_code=502,
            detail=f"Meeting BaaS returned {exc.response.status_code}"
        )

    except httpx.RequestError:

        raise HTTPException(
            status_code=502,
            detail="Unable to connect to Meeting BaaS"
        )

    except Exception:

        logger.exception("Meeting bot creation failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to create meeting bot"
        )


@router.post("/{bot_id}/leave")
async def leave_meeting(bot_id: UUID):
    """Stop the Z-Meet bot; other attendees remain in the meeting."""
    try:
        result = await MeetingBaasService().leave_meeting(str(bot_id))
        return {
            "success": True,
            "message": "Bot departure requested",
            "data": result,
        }
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        if status == 404:
            raise HTTPException(status_code=404, detail="Meeting bot not found") from exc
        if status == 409:
            raise HTTPException(
                status_code=409,
                detail="The bot is no longer active. Check its latest status.",
            ) from exc
        raise HTTPException(status_code=502, detail="Unable to request bot departure") from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail="Unable to connect to Meeting BaaS") from exc


@router.post("/{bot_id}/process")
async def process_meeting(bot_id: UUID, request: Request, scope: Scope):
    try:
        request.app.state.rag_service.repository.manifest(str(bot_id), scope, active_only=False)
        job = request.app.state.processing_service.submit(str(bot_id), scope)
        return {"success": True, "data": job.public()}
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
    except KNOWN_ERRORS as exc:
        raise api_error(exc) from None


@router.get("/{bot_id}/processing")
async def processing_status(bot_id: UUID, request: Request, scope: Scope):
    try:
        job = request.app.state.processing_service.status(str(bot_id), scope)
        return {"success": True, "data": job.public()}
    except FileNotFoundError:
        raise HTTPException(404, "Automatic processing has not been enabled for this meeting") from None
    except PermissionError:
        raise HTTPException(403, "Meeting processing is outside the authorized scope") from None


@router.get("/{bot_id}/transcript")
async def stored_transcript(bot_id: UUID, request: Request, scope: Scope):
    """Read completed transcription immediately, even while the report is pending."""
    from app.rag.metadata import check_scope, metadata_from_source
    from app.services.transcript_preprocessing_service import TranscriptPreprocessingService
    try:
        raw = request.app.state.processing_service.transcripts.load(str(bot_id))
        normalized = TranscriptPreprocessingService().normalize(raw)
        check_scope(metadata_from_source(str(bot_id), normalized), scope)
        return {"success": True, "data": normalized.model_dump(mode="json", exclude={"original_transcript"})}
    except KNOWN_ERRORS as exc:
        raise api_error(exc) from None


# 2. Get Bot Status
@router.get("/{bot_id}/status")
async def get_bot_status(bot_id: UUID):

    try:

        service = MeetingBaasService()

        result = await service.get_bot_status(
            str(bot_id)
        )

        return {
            "success": True,
            "data": result
        }

    except httpx.HTTPError:

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve bot status"
        )


# 3. Get Meeting Details
@router.get("/{bot_id}/details")
async def get_bot_details(bot_id: UUID):

    try:

        service = MeetingBaasService()

        result = await service.get_bot_details(
            str(bot_id)
        )

        return {
            "success": True,
            "data": result
        }

    except httpx.HTTPError:

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve meeting details"
        )


@router.post("/{bot_id}/sync-metadata")
async def sync_meeting_metadata(bot_id: UUID, request: Request, scope: Scope):
    """Fetch existing bot timing; never starts recording, transcription or models."""
    rag = request.app.state.rag_service
    if str(bot_id) in rag.indexing.tasks or str(bot_id) in rag.indexing._deleting:
        raise HTTPException(409, "Wait for meeting indexing to finish before syncing metadata")
    try:
        # Check authorization before fetching or changing any stored metadata.
        rag.repository.manifest(str(bot_id), scope, active_only=False)
        details = await MeetingBaasService().get_bot_details(str(bot_id))
        metadata = MeetingMetadataService(request.app.state.settings).save_provider_details(str(bot_id), details)
        await rag.indexing.refresh_metadata(str(bot_id), scope)
        return {"success": True, "data": metadata, "message": "Meeting timing synchronized"}
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Unable to retrieve meeting metadata") from exc
    except KNOWN_ERRORS as exc:
        raise api_error(exc) from None


# 4. Download Meeting Audio
@router.post("/{bot_id}/download-audio")
async def download_meeting_audio(bot_id: UUID):

    try:

        meeting_service = MeetingBaasService()

        result = await meeting_service.get_bot_details(
            str(bot_id)
        )

        meeting_data = result.get("data", result)

        # Retrieve recording URL
        audio_url = meeting_data.get("audio")

        if not isinstance(audio_url, str) or not audio_url:

            raise HTTPException(
                status_code=409,
                detail="Meeting audio is not available yet"
            )

        # Download audio
        audio_service = AudioService()

        file_path = await audio_service.download_audio(
            audio_url=audio_url,
            bot_id=str(bot_id)
        )

        return {
            "success": True,
            "bot_id": str(bot_id),
            "filename": file_path.name,
            "file_size_bytes": file_path.stat().st_size,
            "status": "downloaded"
        }

    except HTTPException:

        raise

    except httpx.HTTPError:

        raise HTTPException(
            status_code=502,
            detail="Unable to download meeting audio"
        )

    except Exception:

        logger.exception("Audio download failed")

        raise HTTPException(
            status_code=500,
            detail="Audio download failed"
        )

@router.post("/{bot_id}/transcribe")
async def transcribe_meeting(bot_id: UUID, request: Request):

    try:

        result = await request.app.state.processing_service.transcribe(str(bot_id))

        return {
            "success": True,
            "data": result
        }

    except ValueError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc)
        )

    except httpx.HTTPError:

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve meeting recording"
        )

    except Exception:

        logger.exception("Meeting transcription failed")

        raise HTTPException(
            status_code=500,
            detail="Meeting transcription failed"
        )
