from pathlib import Path

from app.audio.audio_service import AudioService
from app.core.config import BACKEND_DIR, Settings


def test_recordings_use_configured_persistent_directory(tmp_path):
    directory = tmp_path / "disk" / "recordings"
    service = AudioService(Settings(_env_file=None, recording_storage_dir=directory))
    assert service.recording_dir == directory
    assert directory.is_dir()


def test_relative_recording_path_resolves_from_backend():
    settings = Settings(_env_file=None, recording_storage_dir=Path("data/recordings"))
    assert settings.recording_storage_path == BACKEND_DIR / "data/recordings"
