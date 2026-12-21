"""Supervise the local Qdrant database and the public API in one Render service."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

BACKEND = Path(__file__).resolve().parents[1]


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def run():
    shutdown = False

    def request_shutdown(signum, frame):
        nonlocal shutdown
        shutdown = True

    for event in (signal.SIGTERM, signal.SIGINT):
        signal.signal(event, request_shutdown)

    os.chdir(BACKEND)
    environment = os.environ.copy()
    # Force the bundled database to loopback; only the API is public.
    environment["QDRANT_URL"] = "http://127.0.0.1:6333"
    database_env = {key: value for key, value in environment.items() if not key.startswith("QDRANT__")}
    if environment.get("QDRANT_API_KEY", "").strip():
        database_env["QDRANT__SERVICE__API_KEY"] = environment["QDRANT_API_KEY"]
    database_root = Path(environment.get("QDRANT_STORAGE_DIR", "/var/data/zmeet/qdrant"))
    database_root.mkdir(parents=True, exist_ok=True)
    config_path = BACKEND / ".cache" / "qdrant-config.json"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps({
        "telemetry_disabled": True,
        "storage": {"storage_path": str(database_root / "storage"),
                    "snapshots_path": str(database_root / "snapshots")},
        "service": {"host": "127.0.0.1", "http_port": 6333,
                    "grpc_port": None, "enable_cors": False},
        "cluster": {"enabled": False},
    }), encoding="utf-8")
    children = []
    try:
        database = subprocess.Popen([str(BACKEND / "qdrant"), "--config-path", str(config_path)], env=database_env)
        children.append(database)
        deadline = time.monotonic() + 60
        # Bypass HTTP proxy settings for this same-machine readiness check.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        while not shutdown:
            if database.poll() is not None:
                raise RuntimeError("Qdrant exited before becoming ready")
            try:
                with opener.open("http://127.0.0.1:6333/readyz", timeout=2) as response:
                    if response.status == 200:
                        break
            except (urllib.error.URLError, TimeoutError):
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError("Qdrant did not become ready within 60 seconds")
            time.sleep(0.25)
        if shutdown:
            return 0
        children.append(subprocess.Popen([
            sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0",
            "--port", environment.get("PORT", "8000"), "--workers", "1",
        ], env=environment))
        while not shutdown:
            if any(child.poll() is not None for child in children):
                raise RuntimeError("A service process exited; stopping both processes")
            time.sleep(0.25)
        return 0
    finally:
        # Stop the API before its database so jobs can shut down cleanly.
        for child in reversed(children):
            stop(child)


if __name__ == "__main__":
    raise SystemExit(run())
