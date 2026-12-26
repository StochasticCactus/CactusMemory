import pytest
from PySide6.QtCore import Qt
from test_library import QUOTE, fixtures

from cactusmemory import shortcuts, store
from cactusmemory.app import Instance
from cactusmemory.engine import Engine
from cactusmemory.search import search
from cactusmemory.settings import Settings
from cactusmemory.window import Window


@pytest.fixture
def desktop(tmp_path, qtbot):
    e = Engine(tmp_path / "profile")
    root = fixtures(tmp_path / "files")
    for i in range(10):
        (root / f"article{i}.md").write_text(f"# Topic {i}\nentropy")
    e.save(roots=[str(root)])
    w = Window(e, shortcuts.Shortcuts(e))
    qtbot.addWidget(w)
    w.present()
    qtbot.waitUntil(lambda: not e.busy)
    yield w, root
    w.shortcuts.close()
    e.shutdown()
    e.deleteLater()


def test_return_state(desktop, qtbot):
    w, _ = desktop
    top = w.field.mapToGlobal(w.field.rect().topLeft())
    w.field.setText("entropy")
    qtbot.waitUntil(lambda: w.list.count() == 13)
    assert w.field.mapToGlobal(w.field.rect().topLeft()) == top
    assert w.list.geometry().bottom() < w.footer.geometry().top()
    for _ in range(9):
        qtbot.keyClick(w.field, Qt.Key_Down)
    qtbot.wait(100)
    scroll = w.list.verticalScrollBar().value()
    assert scroll > 0
    qtbot.keyClick(w.field, Qt.Key_Return)
    qtbot.waitUntil(lambda: hasattr(w.dialog, "view"))
    assert w.dialog.view.isReadOnly()
    qtbot.keyClick(w.dialog, Qt.Key_Escape)
    assert w.list.currentRow() == 9 and w.field.text() == "entropy"
    assert w.list.verticalScrollBar().value() == scroll
    qtbot.mouseClick(w.previous.button, Qt.LeftButton)
    assert w.dialog
    w.dialog.reject()
    w.activateWindow()
    qtbot.wait(50)
    qtbot.keyClick(w.field, Qt.Key_Escape)
    assert not w.field.text()
    qtbot.keyClick(w.field, Qt.Key_Escape)
    assert not w.isVisible()


def test_pdf_and_stale(desktop, qtbot):
    w, root = desktop
    w.field.setText('"' + QUOTE + '"')
    qtbot.waitUntil(lambda: w.list.count() == 1)
    w.open_hit()
    qtbot.waitUntil(lambda: hasattr(w.dialog, "view"))
    assert w.dialog.view.pageNavigator().currentPage() == 2
    assert not w.dialog.doc.render(2, w.size()).isNull()
    w.dialog.reject()
    (root / "book.pdf").write_bytes(b"modified")
    w.open_hit()
    qtbot.waitUntil(lambda: not w.dialog.reveal.isEnabled())
    assert not hasattr(w.dialog, "view")
    w.dialog.reject()


def test_settings_and_activation(desktop, qtbot):
    w, _ = desktop
    dlg = Settings(w)
    dlg.show()
    qtbot.mouseClick(dlg.pause, Qt.LeftButton)
    assert w.e.config["paused"]
    dlg.reject()
    first = Instance(w.e.base)
    first.start(w)
    w.close()
    other = Instance(w.e.base)
    assert first.owner and not other.owner
    qtbot.waitUntil(w.isVisible)
    first.close()


@pytest.mark.parametrize("background", [False, True])
def test_modes(desktop, qtbot, background):
    w, root = desktop
    e = w.e
    e.apply(background=background)
    qtbot.waitUntil(lambda: not e.busy)
    w.close()
    (root / "impl.py").write_text("newvalue")

    def found():
        with store.connect(e.db) as c:
            return bool(search(c, "newvalue"))

    if background:
        qtbot.waitUntil(found, timeout=4500)
    else:
        qtbot.wait(1100)
        assert not found() and not e.watcher.files()
    w.present()
    qtbot.waitUntil(found)
    other = Engine(e.base)
    assert other.config["background"] == background
    other.shutdown()


def test_conflict_and_portal_denial(desktop, monkeypatch):
    w, _ = desktop

    class Fake:
        closed = False

        def __init__(self, sequence, show):
            if sequence == "Alt+X":
                raise ValueError
            self.show = show

        def close(self):
            self.closed = True

    monkeypatch.setattr(shortcuts, "backend", lambda: Fake)
    keys = w.shortcuts
    keys.show.connect(w.present)
    keys.set("Ctrl+J")
    old = keys.binding
    w.close()
    old.show()
    assert w.isVisible()
    keys.set("Alt+X")
    assert keys.error and keys.binding is old and not old.closed

    class Denied(Fake):
        def begin(self, done):
            done(self, False)

    monkeypatch.setattr(shortcuts, "backend", lambda: Denied)
    keys.set("Alt+P")
    assert keys.binding is old
    monkeypatch.setattr(shortcuts, "backend", lambda: Fake)
    keys.set("Alt+N")
    assert old.closed
    keys.set("")
    assert not keys.binding and not w.e.config["shortcut"]


def test_isolated_sample_and_missing_model(desktop, qtbot):
    w, _ = desktop
    e = w.e
    w.switch(True)
    qtbot.waitUntil(lambda: not e.busy)
    w.field.setText("star_flux")
    qtbot.waitUntil(lambda: not w.pending)
    assert w.list.count() == 0
    w.switch(False)
    e.apply(meaning=True)
    qtbot.waitUntil(lambda: not e.busy)
    assert any("Model unavailable" in issue for issue in e.problems)
    w.field.setText("star_flux")
    qtbot.waitUntil(lambda: w.list.count() == 1)
    w.open_hit()
    qtbot.waitUntil(lambda: hasattr(w.dialog, "view"))
    assert "star_flux" in w.dialog.view.toPlainText()
    assert "hiddenoutput" not in w.dialog.view.toPlainText()
    w.dialog.reject()


def test_exclusions_while_paused_and_offline(desktop, qtbot):
    w, root = desktop
    e = w.e
    e.apply(paused=True)
    w.field.setText("integrate_simpson")
    qtbot.waitUntil(lambda: w.list.count() == 1)
    root.rename(root.with_name("offline"))
    e.apply(patterns=["impl.py"])
    assert not w.list.count()
    e.find("integrate_simpson")
    assert not w.list.count()
    qtbot.waitUntil(lambda: not e.busy and not w.pending)
    assert not e.policy_failed and not w.list.count()
    with store.connect(e.db) as con:
        assert not search(con, "impl.py")
        assert search(con, "entropy")
    assert e.config["paused"]


def test_reader_can_close_while_loading(desktop, qtbot, monkeypatch):
    from threading import Event

    from cactusmemory import reader

    w, _ = desktop
    started, release = Event(), Event()
    original = reader.context

    def slow(hit, stop):
        started.set()
        release.wait(5)
        return original(hit, stop)

    monkeypatch.setattr(reader, "context", slow)
    w.field.setText("integrate_simpson")
    qtbot.waitUntil(lambda: w.list.count() == 1)
    w.open_hit()
    try:
        qtbot.waitUntil(started.is_set)
        token = w.dialog.cancelled
        assert w.dialog.note.isVisible()
        w.dialog.reject()
        assert token.is_set() and w.dialog is None
        w.open_hit()
    finally:
        release.set()
    qtbot.waitUntil(lambda: hasattr(w.dialog, "view"))
    assert "integrate_simpson" in w.dialog.view.toPlainText()
    w.dialog.reject()


def test_failed_clear_blocks_search_and_retries_on_restart(desktop, qtbot, monkeypatch):
    w, _ = desktop
    e = w.e
    w.field.setText("entropy")
    qtbot.waitUntil(lambda: w.list.count() > 0)

    def fail(*args):
        raise OSError("simulated disk error")

    with monkeypatch.context() as patch:
        patch.setattr(store, "forget", fail)
        e.clear()
        qtbot.waitUntil(lambda: not e.busy)
        assert e.policy_failed
        e.find("entropy")
        assert not w.list.count()
        assert e.config["pending_clear"] == ["library.db"]
    w.close()
    other = Engine(e.base)
    try:
        qtbot.waitUntil(lambda: not other.busy)
        assert other.config["paused"] and not other.config["pending_clear"]
        with store.connect(other.db) as con:
            assert not search(con, "entropy")
    finally:
        other.shutdown()


def test_large_source_excerpt(tmp_path):
    from cactusmemory.extract import Passage
    from cactusmemory.reader import context
    from cactusmemory.search import Hit

    path = tmp_path / "wide.txt"
    path.write_text("before\n" * 20000 + "x" * 50000 + "needle\nafter")
    p = Passage("wide", "needle", 20001, 20001)
    hit = Hit(path, store.fingerprint(path), p)
    text, first = context(hit, lambda: False)
    assert first == 19801
    assert len(text.splitlines()) == 202
    assert "20001  …" in text and "needle" in text
    assert len(text) < 10000
    assert context(hit, lambda: True) is None


def test_pdf_navigation_find_and_resume(desktop, qtbot):
    w, _ = desktop
    w.field.setText(f'type:pdf "{QUOTE}"')
    qtbot.waitUntil(lambda: w.list.count() == 1)
    w.open_hit()
    qtbot.waitUntil(lambda: hasattr(w.dialog, "view"))
    panel = w.dialog.pdf
    assert panel.nav.currentPage() == 2
    qtbot.waitUntil(lambda: panel.matches.count() == 1)
    assert panel.matches.resultAtIndex(0).page() == 2
    panel.show_pages(True)
    assert panel.thumbs.model().rowCount() == 4
    panel.text_mode(True)
    assert QUOTE in panel.text.toPlainText() and panel.text.isReadOnly()
    panel.text_mode(False)
    panel.field.setText("entropy")
    qtbot.waitUntil(lambda: panel.matches.count() == 2)
    panel.step(1)
    assert panel.nav.currentPage() == 3 and panel.page.value() == 4
    panel.step(-1)
    assert panel.nav.currentPage() == 0
    panel.page.setValue(2)
    assert panel.nav.currentPage() == 1
    panel.zoom(1.25)
    assert panel.view.zoomFactor() > 1
    w.dialog.reject()
    assert list(w.e.config["positions"].values()) == [1]
    w.open_hit()
    qtbot.waitUntil(lambda: hasattr(w.dialog, "view"))
    assert w.dialog.pdf.nav.currentPage() == 2
    w.dialog.reject()


def test_external_open_rechecks_identity(desktop, qtbot, monkeypatch):
    from cactusmemory import reader

    w, root = desktop
    opened = []
    monkeypatch.setattr(
        reader.QDesktopServices,
        "openUrl",
        lambda url: opened.append(url.toLocalFile()) or True,
    )
    w.field.setText("lang:python integrate_simpson")
    qtbot.waitUntil(lambda: w.list.count() == 1)
    w.open_hit()
    qtbot.waitUntil(lambda: w.dialog.actions.isEnabled())
    w.dialog.menu.actions()[2].trigger()
    path = root / "impl.py"
    assert opened == [str(path)]
    path.write_text("changed")
    w.dialog.external()
    assert len(opened) == 1 and "changed" in w.dialog.note.text()
    w.dialog.reject()


def test_formats_stats_and_bad_filter(desktop, qtbot):
    w, root = desktop
    dlg = Settings(w)
    dlg.show()
    qtbot.waitUntil(lambda: "Last scan" in dlg.stats.text())
    assert "vectors" in dlg.stats.text() and "warnings" in dlg.stats.text()
    w.e.apply(paused=True)
    root.rename(root.with_name("gone"))
    dlg.formats["Python"].setChecked(False)
    dlg.apply_formats.click()
    qtbot.waitUntil(lambda: not w.e.busy)
    assert "Python" not in w.e.config["formats"]
    with store.connect(w.e.db) as con:
        assert not search(con, "integrate_simpson")
        assert search(con, "entropy")
    dlg.reject()
    w.field.setText("after:invalid")
    qtbot.waitUntil(lambda: "YYYY" in w.message.text())
    assert not w.pending
