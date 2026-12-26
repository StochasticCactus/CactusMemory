"""Stage redistribution notices alongside PyInstaller resources."""

import shutil
import sysconfig
from importlib.metadata import distribution
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def dependencies():
    """Follow installed runtime and bundler metadata for this platform."""
    pending = [Requirement("cactusmemory"), Requirement("pyinstaller")]
    visited = set()
    emitted = set()
    while pending:
        req = pending.pop()
        name = canonicalize_name(req.name)
        contexts = req.extras | {""}
        for extra in contexts:
            if (name, extra) in visited:
                continue
            visited.add((name, extra))
            dist = distribution(name)
            for item in dist.requires or ():
                child = Requirement(item)
                if child.marker is None or child.marker.evaluate({"extra": extra}):
                    pending.append(child)
            if name != "cactusmemory" and name not in emitted:
                emitted.add(name)
                yield name, dist


def collect(target):
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    shutil.copytree("licenses", target / "licenses")
    for filename in ("LICENSE", "THIRD_PARTY.md", "requirements-dev.txt", "PRIVACY.md"):
        shutil.copyfile(filename, target / filename)
    python_license = Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"
    if python_license.is_file():
        shutil.copyfile(python_license, target / "Python-LICENSE.txt")

    rows = []
    for name, dist in dependencies():
        count = 0
        for entry in dist.files or []:
            if not entry.name.lower().startswith(
                ("license", "copying", "notice", "thirdpartynotices")
            ):
                continue
            source = Path(dist.locate_file(entry))
            if not source.is_file():
                continue
            folder = target / name
            folder.mkdir(exist_ok=True)
            count += 1
            shutil.copyfile(source, folder / f"{count}-{entry.name}")
        rows.append(f"{name} {dist.version} · {count} notice files")
    (target / "inventory.txt").write_text(
        "\n".join(sorted(rows)) + "\n", encoding="utf-8"
    )
