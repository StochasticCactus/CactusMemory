import hashlib
from importlib.metadata import version as installed_version
from pathlib import Path

from scripts.notices import collect
from scripts.package import checksum, version


def test_release_metadata_and_checksum(tmp_path):
    archive = tmp_path / "CactusMemory-sample.zip"
    archive.write_bytes(b"sample")
    digest = hashlib.sha256(b"sample").hexdigest()
    assert checksum(archive).read_text() == f"{digest}  {archive.name}\n"
    assert installed_version("cactusmemory") == version()
    assert f'version: "{version()}"' in Path("CITATION.cff").read_text()


def test_notice_bundle(tmp_path):
    target = tmp_path / "notices"
    collect(target)
    assert (target / "LICENSE").read_bytes() == Path("LICENSE").read_bytes()
    inventory = (target / "inventory.txt").read_text()
    for filename in ("requirements-dev.txt", "PRIVACY.md"):
        assert (target / filename).read_bytes() == Path(filename).read_bytes()
    names = [row.split()[0] for row in inventory.splitlines()]
    assert len(names) == len(set(names))
    for name in (
        "pyside6",
        "pypdf",
        "onnxruntime",
        "striprtf",
        "shiboken6",
        "pyinstaller",
    ):
        assert f"{name} {installed_version(name)} ·" in inventory
    assert not {"pytest", "ruff", "pytest-qt"} & set(names)
    assert not list(target.rglob("*.onnx"))
