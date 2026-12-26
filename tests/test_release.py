import hashlib
import tomllib
from pathlib import Path

from scripts.notices import collect
from scripts.package import checksum, version


def test_release_metadata_and_checksum(tmp_path):
    archive = tmp_path / "CactusMemory-sample.zip"
    archive.write_bytes(b"sample")
    digest = hashlib.sha256(b"sample").hexdigest()
    assert checksum(archive).read_text() == f"{digest}  {archive.name}\n"
    lock = tomllib.loads(Path("uv.lock").read_text())
    assert (
        next(p for p in lock["package"] if p["name"] == "cactusmemory")["version"]
        == version()
    )
    assert f'version: "{version()}"' in Path("CITATION.cff").read_text()


def test_notice_bundle(tmp_path):
    target = tmp_path / "notices"
    collect(target)
    assert (target / "LICENSE").read_bytes() == Path("LICENSE").read_bytes()
    inventory = (target / "inventory.txt").read_text()
    for name in ("pyside6", "pypdf", "onnxruntime", "striprtf"):
        assert name in inventory
    assert not list(target.rglob("*.onnx"))
