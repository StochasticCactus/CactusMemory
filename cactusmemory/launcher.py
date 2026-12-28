"""Expose a wheel's Linux desktop entry outside its Python environment."""

import os
import site
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ENTRY = "org.cactusmemory.CactusMemory.desktop"
ICON = "icons/hicolor/scalable/apps/cactusmemory.svg"
MARKER = "X-CactusMemory-PythonLauncher=true"


def _value(path):
    value = str(path)
    if not path.is_absolute() or any(ord(c) < 32 for c in value):
        raise ValueError("Expected an absolute path without control characters")
    return value.replace("\\", "\\\\")


def _command(path):
    # Desktop entries have two escape layers: string values and Exec quoting.
    value = str(path).replace("%", "%%")
    for char in ("\\", '"', "$", "`"):
        value = value.replace(char, "\\" + char)
    return '"' + value.replace("\\", "\\\\") + '"'


def _entry(template, executable, icon):
    command = _command(executable)
    return template.replace(
        "Exec=cactusmemory --show",
        f"Exec={command} --show\nTryExec={_value(executable)}\n{MARKER}",
    ).replace("Icon=cactusmemory", f"Icon={_value(icon)}")


def _prefix():
    # pip --user puts the script and desktop files under the user base.
    if site.USER_SITE and Path(__file__).is_relative_to(site.USER_SITE):
        return Path(site.getuserbase())
    return Path(sys.prefix)


def register(*, remove=False):
    """Create a per-user launcher for an isolated installation on first use."""
    if sys.platform != "linux" or getattr(sys, "frozen", False):
        return
    prefix = _prefix()
    share = prefix / "share"
    source = share / "applications" / ENTRY
    icon = share / ICON
    executable = prefix / "bin/cactusmemory"
    if not (source.is_file() and icon.is_file() and os.access(executable, os.X_OK)):
        return

    data = Path(os.environ.get("XDG_DATA_HOME") or "")
    if not data.is_absolute():
        data = Path.home() / ".local/share"
    target = data / "applications" / ENTRY
    # An activated environment may temporarily prepend its own share directory
    # to XDG_DATA_DIRS. The desktop session won't inherit that change.
    if prefix in (Path("/usr"), Path("/usr/local")) or target.is_symlink():
        return
    template = source.read_text(encoding="utf-8")
    if "Exec=cactusmemory --show" not in template:
        return
    content = _entry(template, executable, icon)
    if remove:
        # pip removes the original files under the installation prefix.
        if (
            target != source
            and target.is_file()
            and target.read_text(encoding="utf-8") == content
        ):
            target.unlink()
        return
    if target.exists():
        if not target.is_file():
            return
        current = target.read_text(encoding="utf-8")
        if current == content:
            return
        if target != source and MARKER not in current.splitlines():
            # A user or the standalone installer already owns the menu entry.
            return
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as directory:
        temporary = Path(directory) / ENTRY
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(target)
