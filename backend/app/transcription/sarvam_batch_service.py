import os
import json
import logging

from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from sarvamai import SarvamAI


load_dotenv()

logger = logging.getLogger(__name__)


class SarvamBatchService:

    def __init__(self):

        self.api_key = os.getenv("SARVAM_API_KEY")

        if not self.api_key:
            raise ValueError("Sarvam API key is missing")

        self.client = SarvamAI(
            api_subscription_key=self.api_key
        )

        self.model = os.getenv(
            "SARVAM_BATCH_MODEL",
            "saaras:v4"
        )

        self.mode = os.getenv(
            "SARVAM_BATCH_MODE",
            "transcribe"
        )

        self.language = os.getenv(
            "SARVAM_BATCH_LANGUAGE",
            "unknown"
        )

        self.with_diarization = (
            os.getenv(
                "SARVAM_BATCH_DIARIZATION",
                "true"
            ).lower() == "true"
        )

        self.poll_interval = int(
            os.getenv("SARVAM_BATCH_POLL_INTERVAL", "5")
        )

        self.timeout = int(
            os.getenv("SARVAM_BATCH_TIMEOUT", "1800")
        )

        self.output_dir = Path(
            os.getenv(
                "SARVAM_BATCH_OUTPUT_DIR",
                "data/transcripts"
            )
        )

        self.output_dir.mkdir(
            parents=True,
            exist_ok=True
        )

    def transcribe(self, audio_path: Path):

        audio_path = Path(audio_path)

        # Step 1: Validate audio file
        if not audio_path.is_file():
            raise FileNotFoundError(
                f"Audio file not found: {audio_path.name}"
            )

        if audio_path.stat().st_size == 0:
            raise ValueError("Audio file is empty")

        # Separate directory for each transcription
        job_output_dir = self.output_dir / str(uuid4())

        job_output_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        # Step 2: Create batch job
        job = self.client.speech_to_text_job.create_job(
            model=self.model,
            mode=self.mode,
            language_code=self.language,
            with_diarization=self.with_diarization
        )

        logger.info("Sarvam batch job created")

        # Step 3: Upload audio
        job.upload_files(
            file_paths=[str(audio_path)]
        )

        logger.info("Audio uploaded successfully")

        # Step 4: Start transcription
        job.start()

        logger.info("Batch transcription started")

        # Step 5: Wait for completion
        job.wait_until_complete(
            poll_interval=self.poll_interval,
            timeout=self.timeout
        )

        # Step 6: Check processing results
        file_results = job.get_file_results()

        if not file_results.get("successful"):
            raise RuntimeError(
                "Sarvam batch transcription failed"
            )

        # Step 7: Download transcript
        job.download_outputs(
            output_dir=str(job_output_dir)
        )

        # Step 8: Read JSON output
        json_files = list(
            job_output_dir.rglob("*.json")
        )

        if not json_files:
            raise RuntimeError(
                "Transcript JSON file not found"
            )

        with json_files[0].open(
            "r",
            encoding="utf-8"
        ) as file:

            result = json.load(file)

        logger.info("Batch transcription completed")

        # Step 9: Return structured result
        return {
            "status": "completed",
            "model": self.model,
            "transcript": result.get("transcript"),
            "language_code": result.get("language_code"),
            "diarized_transcript": result.get(
                "diarized_transcript"
            ),
            "raw_result": result
        }