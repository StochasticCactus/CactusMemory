import sys
from pathlib import Path

import pytest

from cactusmemory import launcher


@pytest.fixture
def install(tmp_path, monkeypatch):
    prefix = tmp_path / "Test 50% $HOME"
    data = tmp_path / "user data"
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(launcher, "_prefix", lambda: prefix)
    monkeypatch.setenv("XDG_DATA_HOME", str(data))
    app = prefix / "bin/cactusmemory"
    app.parent.mkdir(parents=True)
    app.touch(mode=0o755)
    for dest in (Path("applications") / launcher.ENTRY, Path(launcher.ICON)):
        target = prefix / "share" / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((Path("scripts") / target.name).read_bytes())
    return prefix, data / "applications" / launcher.ENTRY


def test_register_and_remove(install):
    prefix, entry = install
    launcher.register()
    content = entry.read_text()
    assert 'Exec="' in content
    assert r'Test 50%% \\$HOME/bin/cactusmemory" --show' in content
    assert f"TryExec={prefix}/bin/cactusmemory" in content
    assert f"Icon={prefix}/share/{launcher.ICON}" in content
    before = entry.stat()
    launcher.register()
    assert entry.stat().st_ino == before.st_ino
    launcher.register(remove=True)
    assert not entry.exists()
    assert (prefix / "share/applications" / launcher.ENTRY).is_file()


def test_keep_existing_desktop_entry(install):
    _, entry = install
    entry.parent.mkdir(parents=True)
    entry.write_text("Exec=/standalone/cactusmemory --show")
    launcher.register()
    launcher.register(remove=True)
    assert entry.read_text() == "Exec=/standalone/cactusmemory --show"
    entry.unlink()
    entry.symlink_to("missing")
    launcher.register()
    assert entry.is_symlink()


def test_default_data_dir(install, monkeypatch, tmp_path):
    _, entry = install
    monkeypatch.setenv("XDG_DATA_HOME", "relative")
    monkeypatch.setenv("HOME", str(tmp_path))
    launcher.register()
    assert (tmp_path / ".local/share/applications" / entry.name).is_file()


def test_no_registration_for_frozen_or_macos(install, monkeypatch):
    prefix, entry = install
    monkeypatch.setattr(sys, "platform", "darwin")
    launcher.register()
    assert not entry.exists()
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    launcher.register()
    assert not entry.exists()


def test_activated_environment_data_dirs(install, monkeypatch):
    prefix, entry = install
    monkeypatch.setenv("XDG_DATA_DIRS", str(prefix / "share"))
    launcher.register()
    assert entry.exists()


def test_pip_user_prefix(install, monkeypatch):
    prefix, _ = install
    monkeypatch.setenv("XDG_DATA_HOME", str(prefix / "share"))
    target = prefix / "share/applications" / launcher.ENTRY
    launcher.register()
    assert f"TryExec={prefix}/bin/cactusmemory" in target.read_text()
    launcher.register(remove=True)
    assert target.is_file()  # pip owns this copy


def test_invalid_path():
    with pytest.raises(ValueError):
        launcher._value(Path("/example\nName=other"))
