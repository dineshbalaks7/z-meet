from contextlib import nullcontext
from types import SimpleNamespace
import urllib.error

import pytest

from deploy import start


def test_ephemeral_mode_overrides_old_unwritable_disk_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(start, "BACKEND", tmp_path)
    source = {"ZMEET_STORAGE_MODE": "ephemeral", "QDRANT_STORAGE_DIR": "/var/data/zmeet/qdrant",
              "RAG_STORAGE_DIR": "/var/data/zmeet/rag", "GROQ_API_KEY": "test-key"}
    result = start.storage_environment(source)
    assert result["QDRANT_STORAGE_DIR"] == str(tmp_path / "data" / "qdrant")
    assert result["RAG_STORAGE_DIR"] == str(tmp_path / "data" / "rag")
    assert result["GROQ_API_KEY"] == "test-key"
    assert source["RAG_STORAGE_DIR"] == "/var/data/zmeet/rag"


def test_persistent_mode_preserves_configured_paths():
    source = {"ZMEET_STORAGE_MODE": "persistent", "QDRANT_STORAGE_DIR": "/var/data/zmeet/qdrant"}
    assert start.storage_environment(source) == source


class Process:
    def __init__(self, result=None):
        self.result = result
        self.stopped = False

    def poll(self):
        return self.result

    def terminate(self):
        self.stopped = True

    def wait(self, timeout=None):
        return 0


@pytest.fixture
def launcher(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(start, "BACKEND", tmp_path)
    monkeypatch.setattr(start.signal, "signal", lambda *args: None)
    monkeypatch.setenv("QDRANT_STORAGE_DIR", str(tmp_path / "disk"))
    monkeypatch.setenv("QDRANT_API_KEY", "test-key")
    return monkeypatch


def test_api_waits_for_database_and_failure_stops_database(launcher):
    calls = []
    database = Process()
    api = Process(result=1)

    def spawn(command, env):
        calls.append((command, env))
        return database if len(calls) == 1 else api

    launcher.setattr(start.subprocess, "Popen", spawn)
    launcher.setattr(start.urllib.request, "build_opener", lambda *args: SimpleNamespace(
        open=lambda *args, **kwargs: nullcontext(SimpleNamespace(status=200))))
    launcher.setenv("QDRANT_URL", "https://obsolete.example")
    launcher.setenv("QDRANT__SERVICE__HOST", "0.0.0.0")
    with pytest.raises(RuntimeError, match="service process exited"):
        start.run()
    assert database.stopped
    assert len(calls) == 2
    assert calls[1][1]["QDRANT_URL"] == "http://127.0.0.1:6333"
    assert "QDRANT__SERVICE__HOST" not in calls[0][1]
    assert calls[0][1]["QDRANT__SERVICE__API_KEY"] == "test-key"


def test_database_timeout_cleans_up_without_starting_api(launcher):
    database = Process()
    calls = []

    def spawn(*args, **kwargs):
        calls.append(args)
        return database

    def unreachable(*args, **kwargs):
        raise urllib.error.URLError("not ready")

    launcher.setattr(start.subprocess, "Popen", spawn)
    launcher.setattr(start.urllib.request, "build_opener", lambda *args: SimpleNamespace(open=unreachable))
    times = iter([0, 61])
    launcher.setattr(start.time, "monotonic", lambda: next(times))
    with pytest.raises(RuntimeError, match="60 seconds"):
        start.run()
    assert database.stopped
    assert len(calls) == 1
