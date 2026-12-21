"""Atomic JSON storage for a single local API worker; no provider calls."""

import json
import os
from pathlib import Path
from uuid import UUID, uuid4

from app.schemas.meeting_intelligence import IntelligenceJob, JobStatus, MeetingIntelligenceReport


def canonical_bot_id(bot_id: str) -> str:
    return str(UUID(str(bot_id)))


def atomic_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


class TranscriptRepository:
    def __init__(self, directory: Path):
        self.directory = directory

    def load(self, bot_id: str) -> dict:
        bot_id = canonical_bot_id(bot_id)
        canonical = self.directory / f"{bot_id}.json"
        if canonical.is_file():
            candidates = [canonical]
        else:
            # Actual inspected Batch output: <job_uuid>/<bot_uuid>.flac.json.
            candidates = list(self.directory.glob(f"*/{bot_id}.flac.json"))
            candidates += list(self.directory.glob(f"*/{bot_id}.json"))
        if not candidates:
            raise FileNotFoundError("No completed transcript for this bot")
        path = max(candidates, key=lambda candidate: candidate.stat().st_mtime_ns)
        if not path.resolve().is_relative_to(self.directory.resolve()):
            raise ValueError("Transcript path escapes storage directory")
        with path.open(encoding="utf-8") as stream:
            result = json.load(stream)
        if not isinstance(result, dict):
            raise ValueError("Transcript JSON must be an object")
        if result.get("status", "completed") != "completed":
            raise ValueError("Transcript is not completed")
        return result

    def save(self, bot_id: str, result: dict) -> None:
        atomic_json(self.directory / f"{canonical_bot_id(bot_id)}.json", result)


class MeetingIntelligenceRepository:
    def __init__(self, directory: Path):
        self.directory = directory

    def _path(self, bot_id: str, name: str) -> Path:
        return self.directory / canonical_bot_id(bot_id) / name

    def report(self, bot_id: str) -> MeetingIntelligenceReport | None:
        path = self._path(bot_id, "report.json")
        return MeetingIntelligenceReport.model_validate_json(path.read_text(encoding="utf-8")) if path.is_file() else None

    def save_report(self, report: MeetingIntelligenceReport) -> None:
        atomic_json(self._path(report.bot_id, "report.json"), report.model_dump(mode="json"))

    def job(self, bot_id: str) -> IntelligenceJob | None:
        path = self._path(bot_id, "status.json")
        return IntelligenceJob.model_validate_json(path.read_text(encoding="utf-8")) if path.is_file() else None

    def save_job(self, bot_id: str, status: JobStatus, error: str | None = None) -> IntelligenceJob:
        job = IntelligenceJob(bot_id=canonical_bot_id(bot_id), status=status, error=error)
        atomic_json(self._path(bot_id, "status.json"), job.model_dump(mode="json"))
        return job

    def acquire(self, bot_id: str) -> bool:
        path = self._path(bot_id, "processing.lock")
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return False
        os.close(descriptor)
        return True

    def release(self, bot_id: str) -> None:
        self._path(bot_id, "processing.lock").unlink(missing_ok=True)

    def recover_interrupted_jobs(self) -> None:
        # Called once by app lifespan. This local queue deliberately uses one worker.
        for path in self.directory.glob("*/status.json"):
            try:
                job = IntelligenceJob.model_validate_json(path.read_text(encoding="utf-8"))
            except ValueError:
                # One damaged status file must not prevent health/startup for all bots.
                try:
                    self.save_job(path.parent.name, JobStatus.failed, "Stored job status is invalid; submit again.")
                except ValueError:
                    continue
                self.release(path.parent.name)
                continue
            if job.status in (JobStatus.pending, JobStatus.processing):
                try:
                    report = self.report(job.bot_id)
                except ValueError:
                    report = None
                self.save_job(
                    job.bot_id, JobStatus.completed if report else JobStatus.failed,
                    None if report else "Processing interrupted by server restart; submit again.",
                )
            self.release(job.bot_id)
        for path in self.directory.glob("*/processing.lock"):
            path.unlink(missing_ok=True)
