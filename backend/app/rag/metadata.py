"""Deterministic scope enforcement. Query filters never grant access."""

import hashlib
import json
import unicodedata

from app.schemas.meeting_rag import AccessScope, MeetingMetadata, RagFilters


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()


def normalize_question(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).split())


def check_scope(metadata: MeetingMetadata, scope: AccessScope) -> None:
    if scope.organization_id is not None and metadata.organization_id != scope.organization_id:
        raise PermissionError("Meeting is outside the authorized organization")
    if scope.project_ids and metadata.project_id not in scope.project_ids:
        raise PermissionError("Meeting is outside the authorized projects")


def check_filters(filters: RagFilters, scope: AccessScope) -> None:
    if scope.organization_id is not None and filters.organization_id not in (None, scope.organization_id):
        raise PermissionError("Organization filter is outside authorized scope")
    if scope.project_ids and filters.project_id and filters.project_id not in scope.project_ids:
        raise PermissionError("Project filter is outside authorized scope")


def metadata_from_source(bot_id: str, normalized) -> MeetingMetadata:
    source = normalized.metadata
    # Only use explicitly stored source metadata. Bot UUID is the stable meeting key.
    return MeetingMetadata(
        bot_id=bot_id, meeting_id=source.get("meeting_id") or bot_id,
        organization_id=source.get("organization_id"), project_id=source.get("project_id"),
        meeting_title=source.get("title"), meeting_date=source.get("meeting_date"),
        started_at=source.get("started_at"), ended_at=source.get("ended_at"),
        duration_seconds=source.get("duration_seconds"), meeting_timezone=source.get("meeting_timezone"),
        language=normalized.language_code,
    )
