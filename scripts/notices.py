"""Stage redistribution notices alongside PyInstaller resources."""

import shutil
import sysconfig
import tomllib
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path


def collect(target):
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    shutil.copytree("licenses", target / "licenses")
    for filename in ("LICENSE", "THIRD_PARTY.md", "uv.lock"):
        shutil.copyfile(filename, target / filename)
    python_license = Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"
    if python_license.is_file():
        shutil.copyfile(python_license, target / "Python-LICENSE.txt")

    lock = tomllib.loads(Path("uv.lock").read_text())
    packages = {p["name"]: p for p in lock["package"]}
    pending = ["cactusmemory", "pyinstaller"]
    seen = set()
    rows = []
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        pending.extend(dep["name"] for dep in packages[name].get("dependencies", []))
        if name == "cactusmemory":
            continue
        try:
            dist = distribution(name)
        except PackageNotFoundError:
            # A cross-platform lock can include packages for the other OS.
            continue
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
