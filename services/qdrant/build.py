"""Install the pinned official Linux binary, verifying its release checksum."""

import hashlib
from pathlib import Path
import shutil
import tarfile
import tempfile
import urllib.request

VERSION = "v1.20.4"
ASSET = "qdrant-x86_64-unknown-linux-musl.tar.gz"
SHA256 = "fedecfafd69993441912f779323b8a016145c05ec00feafc13ca71984c09fe38"


def main():
    url = f"https://github.com/qdrant/qdrant/releases/download/{VERSION}/{ASSET}"
    with tempfile.TemporaryDirectory() as directory:
        archive = Path(directory) / ASSET
        with urllib.request.urlopen(url, timeout=120) as response, archive.open("wb") as output:
            shutil.copyfileobj(response, output)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
            raise RuntimeError("Qdrant release checksum mismatch")
        with tarfile.open(archive) as source:
            matches = [item for item in source.getmembers() if item.isfile() and Path(item.name).name == "qdrant"]
            if len(matches) != 1:
                raise RuntimeError("Expected one Qdrant executable")
            # Copy only the executable; never extract archive paths onto disk.
            with source.extractfile(matches[0]) as executable, Path("qdrant").open("wb") as output:
                shutil.copyfileobj(executable, output)
        Path("qdrant").chmod(0o755)
    print(f"Installed verified Qdrant {VERSION}")


if __name__ == "__main__":
    main()
