import os
from typing import BinaryIO

from dotenv import load_dotenv
from sarvamai import SarvamAI

load_dotenv()


class SarvamService:

    def __init__(self):

        api_key = os.getenv("SARVAM_API_KEY")

        if not api_key:
            raise ValueError("SARVAM_API_KEY is not configured")

        self.client = SarvamAI(
            api_subscription_key=api_key
        )

        self.model = os.getenv(
            "SARVAM_MODEL",
            "saaras:v3"
        )

    def transcribe(
        self,
        audio_file: BinaryIO,
        filename: str,
        content_type: str
    ) -> dict:

        response = self.client.speech_to_text.transcribe(
            file=(filename, audio_file, content_type),
            model=self.model,
            language_code="unknown",
            mode="transcribe"
        )

        return response.model_dump()