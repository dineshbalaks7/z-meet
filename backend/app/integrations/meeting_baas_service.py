import os

import httpx
from dotenv import load_dotenv

load_dotenv()


class MeetingBaasService:

    def __init__(self):

        self.api_key = os.getenv("MEETING_BAAS_API_KEY")

        self.base_url = os.getenv(
            "MEETING_BAAS_BASE_URL",
            "https://api.meetingbaas.com/v2"
        ).rstrip("/")

        self.bot_name = os.getenv(
            "MEETING_BAAS_BOT_NAME",
            "Z-Meet AI Assistant"
        )

        if not self.api_key:
            raise ValueError("Meeting BaaS API key is missing")

        self.headers = {
            "x-meeting-baas-api-key": self.api_key,
            "Content-Type": "application/json"
        }

    # 1. Send bot to meeting
    async def join_meeting(self, meeting_url: str):

        payload = {
            "meeting_url": meeting_url,
            "bot_name": self.bot_name,
            "recording_mode": "audio_only",
            "transcription_enabled": False,
            "allow_multiple_bots": False
        }

        async with httpx.AsyncClient(timeout=60) as client:

            response = await client.post(
                f"{self.base_url}/bots",
                headers=self.headers,
                json=payload
            )

            response.raise_for_status()

            return response.json()

    async def leave_meeting(self, bot_id: str):
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{self.base_url}/bots/{bot_id}/leave",
                headers=self.headers,
            )
            response.raise_for_status()
            return response.json()

    # 2. Retrieve bot status
    async def get_bot_status(self, bot_id: str):

        async with httpx.AsyncClient(timeout=30) as client:

            response = await client.get(
                f"{self.base_url}/bots/{bot_id}/status",
                headers=self.headers
            )

            response.raise_for_status()

            return response.json()

    # 3. Retrieve meeting details
    async def get_bot_details(self, bot_id: str):

        async with httpx.AsyncClient(timeout=30) as client:

            response = await client.get(
                f"{self.base_url}/bots/{bot_id}",
                headers=self.headers
            )

            response.raise_for_status()

            return response.json()
