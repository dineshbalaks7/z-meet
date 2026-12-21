from pathlib import Path

import httpx

from app.core.config import Settings, get_settings


class AudioService:

    def __init__(self, settings: Settings | None = None):

        config = settings if settings is not None else get_settings()
        self.recording_dir = config.recording_storage_path

        self.recording_dir.mkdir(
            parents=True,
            exist_ok=True
        )

    async def download_audio(
        self,
        audio_url: str,
        bot_id: str
    ) -> Path:

        file_path = self.recording_dir / f"{bot_id}.flac"

        temp_path = file_path.with_suffix(".part")

        try:

            async with httpx.AsyncClient(
                timeout=120,
                follow_redirects=True
            ) as client:

                async with client.stream(
                    "GET",
                    audio_url
                ) as response:

                    response.raise_for_status()

                    with temp_path.open("wb") as file:

                        async for chunk in response.aiter_bytes(
                            chunk_size=65536
                        ):

                            file.write(chunk)

            temp_path.replace(file_path)

            return file_path

        except Exception:

            temp_path.unlink(missing_ok=True)

            raise
