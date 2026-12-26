"""Name the tested archive and produce a SHA-256 sidecar for release staging."""

import hashlib
import subprocess
import sys
import tomllib
from pathlib import Path


def version():
    return tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"]


def checksum(archive):
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    sidecar = archive.with_name(archive.name + ".sha256")
    sidecar.write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    return sidecar


def package(dist):
    prefix = f"CactusMemory-{version()}"
    if sys.platform == "darwin":
        archive = dist / f"{prefix}-macOS-arm64.zip"
        archive.unlink(missing_ok=True)
        subprocess.run(
            ["ditto", "-c", "-k", "--keepParent", dist / "CactusMemory.app", archive],
            check=True,
        )
    else:
        archive = dist / f"{prefix}-linux-x86_64.tar.gz"
        subprocess.run(["tar", "-czf", archive, "-C", dist, "cactusmemory"], check=True)
    print(checksum(archive).read_text(), end="")
