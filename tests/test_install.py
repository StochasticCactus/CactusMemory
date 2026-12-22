"""Exercise the consent dialog, the worker and the visible Settings feedback together."""

import ssl
from hashlib import sha256
from io import BytesIO
from threading import Event
from urllib.error import URLError

import pytest
from PySide6.QtWidgets import QMessageBox, QScrollArea

from cactusmemory import meaning
from cactusmemory.engine import Engine
from cactusmemory.settings import Settings
from cactusmemory.shortcuts import Shortcuts
from cactusmemory.window import Window


@pytest.fixture
def preferences(tmp_path, qtbot, monkeypatch):
    e = Engine(tmp_path / "profile")
    w = Window(e, Shortcuts(e))
    qtbot.addWidget(w)
    e.save(paused=True)
    w.present(490)
    dlg = Settings(w)
    dlg.resize(490, 380)
    dlg.show()
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    yield dlg
    e.shutdown()
    dlg.close()
    e.deleteLater()


def test_progress_before_first_byte_then_reopen_and_cancel(
    preferences, qtbot, monkeypatch
):
    dlg = preferences
    e = dlg.e
    connected = Event()
    resume = Event()

    class SlowFile(BytesIO):
        def read1(self, n):
            if self.tell():
                resume.wait(5)
            return self.read(64000)

    def open_file(name):
        connected.wait(5)
        return SlowFile(b"x" * 128000)

    monkeypatch.setattr(meaning, "_download", open_file)
    dlg.meaning.click()
    assert dlg.cancel.isVisible() and dlg.bar.isVisible()
    assert "Connecting" in dlg.install_note.text()
    connected.set()
    qtbot.waitUntil(lambda: e.install_progress.received == 64000)
    assert "Downloading" in dlg.install_note.text()
    scroll = dlg.findChild(QScrollArea).verticalScrollBar()
    scroll.setValue(scroll.maximum())
    assert not dlg.install_note.visibleRegion().isEmpty()
    assert not dlg.bar.visibleRegion().isEmpty()
    dlg.hide()
    other = Settings(dlg.win)
    other.show()
    assert other.install_note.text() == dlg.install_note.text()
    other.cancel.click()
    assert "Cancelling" in other.install_note.text()
    resume.set()
    qtbot.waitUntil(lambda: not e.busy)
    assert "cancelled" in other.install_note.text()
    assert not other.bar.isVisible() and not other.meaning.isChecked()
    assert not e.model.folder.exists()
    other.reject()


def test_error_survives_refresh_and_retry(preferences, qtbot, monkeypatch):
    dlg = preferences
    e = dlg.e

    def timeout(name):
        raise URLError(TimeoutError())

    monkeypatch.setattr(meaning, "_download", timeout)
    dlg.meaning.click()
    qtbot.waitUntil(lambda: not e.busy)
    e.status.emit("Checking folders…")
    assert "timed out" in dlg.install_note.text()
    assert dlg.retry.isVisible() and not dlg.meaning.isChecked()
    assert not e.model.folder.exists()
    files = {"onnx/model.onnx": b"weights", "tokenizer.json": b"tokens"}
    monkeypatch.setattr(
        meaning, "FILES", {k: (len(v), sha256(v).hexdigest()) for k, v in files.items()}
    )
    monkeypatch.setattr(meaning, "_download", lambda name: BytesIO(files[name]))
    amounts = []
    e.install_changed.connect(
        lambda: amounts.append(e.install_progress.received) if e.installing else None
    )
    dlg.retry.click()
    qtbot.waitUntil(lambda: not e.busy)
    assert amounts == sorted(amounts) and 7 in amounts and amounts[-1] == 13
    assert "verified and installed" in dlg.install_note.text()
    assert dlg.meaning.isChecked() and not dlg.retry.isVisible()
    assert (e.model.folder / "tokenizer.json").read_bytes() == b"tokens"


def test_cancel_while_waiting(preferences, qtbot, monkeypatch):
    dlg = preferences
    e = dlg.e
    requested = []
    wait = Event()
    monkeypatch.setattr(meaning, "_download", lambda name: requested.append(name))
    e.start(lambda stop: wait.wait(3), "Working")
    dlg.meaning.click()
    assert e.install_queued and dlg.cancel.isVisible()
    dlg.cancel.click()
    wait.set()
    qtbot.waitUntil(lambda: not e.busy)
    assert not requested and not e.installing_or_queued


def test_no_consent_no_network(preferences, monkeypatch):
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.No)
    preferences.meaning.click()
    assert not preferences.e.busy and not preferences.e.installing_or_queued
    assert not preferences.meaning.isChecked()


def test_fedora_ca_path(monkeypatch):
    from types import SimpleNamespace

    seen = []
    context = SimpleNamespace(
        cert_store_stats=lambda: {"x509_ca": 20},
        load_verify_locations=lambda **kw: seen.append(kw["cafile"]),
    )
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.delenv("SSL_CERT_DIR", raising=False)
    monkeypatch.setattr(ssl, "create_default_context", lambda: context)
    monkeypatch.setattr(
        ssl, "get_default_verify_paths", lambda: SimpleNamespace(cafile=None)
    )
    monkeypatch.setattr(meaning.Path, "is_file", lambda self: True)
    monkeypatch.setattr(
        meaning.urllib.request, "urlopen", lambda url, **kw: kw["context"]
    )
    assert meaning._download("tokenizer.json") is context
    assert seen == ["/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem"]
    monkeypatch.setattr(meaning.Path, "is_file", lambda self: False)
    context.cert_store_stats = lambda: {"x509_ca": 0}
    meaning.tls_context()
    assert seen[-1] == meaning.certifi.where()
    monkeypatch.setenv("SSL_CERT_FILE", "custom.pem")
    meaning.tls_context()
    assert len(seen) == 2
    assert "certificates" in meaning.install_error(
        URLError(ssl.SSLCertVerificationError())
    )
