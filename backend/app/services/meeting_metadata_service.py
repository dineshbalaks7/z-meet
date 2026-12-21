"""Persist provider meeting timing without regenerating transcription or reports."""

import json
import math
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.repositories.meeting_intelligence_repository import (
    MeetingIntelligenceRepository, TranscriptRepository, atomic_json, canonical_bot_id,
)


def parse_timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo is not None else None
    except ValueError:
        return None


class MeetingMetadataService:
    def __init__(self, settings):
        self.settings = settings
        self.transcripts = TranscriptRepository(settings.transcript_storage_path)
        self.reports = MeetingIntelligenceRepository(settings.intelligence_storage_path)

    def save_user_title(self, bot_id, title):
        bot_id = canonical_bot_id(bot_id)
        metadata_path = self.settings.intelligence_storage_path / bot_id / "metadata.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.is_file() else {}
        metadata.update(title=title, title_source="user")
        self._persist(bot_id, metadata_path, metadata)
        return metadata

    def save_provider_details(self, bot_id, details):
        bot_id = canonical_bot_id(bot_id)
        data = details
        while isinstance(data, dict) and isinstance(data.get("data"), dict):
            data = data["data"]
        if not isinstance(data, dict):
            raise ValueError("Invalid meeting metadata response")
        metadata_path = self.settings.intelligence_storage_path / bot_id / "metadata.json"
        previous = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.is_file() else {}
        metadata = dict(previous)
        zone = ZoneInfo(self.settings.meeting_timezone)
        started = parse_timestamp(data.get("joined_at"))
        ended = parse_timestamp(data.get("exited_at"))
        if started:
            metadata.update(started_at=started.isoformat(), meeting_date=started.astimezone(zone).date().isoformat(), meeting_timezone=self.settings.meeting_timezone)
        elif isinstance(data.get("meeting_date"), str):
            try:
                metadata["meeting_date"] = date.fromisoformat(data["meeting_date"]).isoformat()
            except ValueError:
                pass
        if ended:
            metadata["ended_at"] = ended.isoformat()
        duration = data.get("duration_seconds")
        if isinstance(duration, (int, float)) and not isinstance(duration, bool) and math.isfinite(duration) and duration >= 0:
            metadata["duration_seconds"] = float(duration)
        elif started and ended and ended >= started:
            metadata["duration_seconds"] = (ended - started).total_seconds()
        title = data.get("meeting_title") or data.get("title")
        if metadata.get("title_source") != "user" and isinstance(title, str) and title.strip():
            metadata["title"] = title.strip()
        if isinstance(data.get("participants"), list):
            names = []
            for person in data["participants"]:
                name = (person.get("display_name") or person.get("name")) if isinstance(person, dict) else person
                if isinstance(name, str) and name.strip():
                    names.append(name.strip())
            if names:
                metadata["participants"] = list(dict.fromkeys(names))
        self._persist(bot_id, metadata_path, metadata)
        return metadata

    def _persist(self, bot_id, metadata_path, metadata):
        atomic_json(metadata_path, metadata)
        try:
            raw = self.transcripts.load(bot_id)
        except FileNotFoundError:
            raw = None
        if raw is not None:
            current_metadata = raw.get("meeting_metadata")
            raw["meeting_metadata"] = {**(current_metadata if isinstance(current_metadata, dict) else {}), **metadata}
            self.transcripts.save(bot_id, raw)
        report = self.reports.report(bot_id)
        if report:
            report.transcript.metadata.update(metadata)
            report.transcript.original_transcript["meeting_metadata"] = dict(report.transcript.metadata)
            for key in ("meeting_date", "duration_seconds", "started_at", "ended_at"):
                if key in metadata:
                    setattr(report.minutes, key, metadata[key])
            if metadata.get("title") and (metadata.get("title_source") == "user" or not report.minutes.title):
                report.minutes.title = metadata["title"]
            self.reports.save_report(report)
