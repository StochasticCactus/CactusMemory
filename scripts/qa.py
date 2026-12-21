"""Render the real application on a fresh sample profile."""

import tempfile
from pathlib import Path

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from cactusmemory.engine import Engine
from cactusmemory.shortcuts import Shortcuts
from cactusmemory.window import Window


def wait(test):
    for _ in range(300):
        QTest.qWait(20)
        if test():
            QTest.qWait(150)
            return
    raise TimeoutError


def capture():
    app = QApplication([])
    dest = Path("docs/screens")
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        e = Engine(Path(d).resolve())
        w = Window(e, Shortcuts(e))
        for size in [732, 490]:
            w.field.clear()
            w.present(size)
            wait(lambda: not e.busy)
            w.grab().save(str(dest / f"home-{size}.png"))
            w.switch(True)
            wait(lambda: not e.busy)
            w.field.setText("entropy")
            wait(lambda: w.list.count() >= 4)
            w.grab().save(str(dest / f"search-{size}.png"))
            w.open_hit()
            QTest.qWait(250)
            w.dialog.grab().save(str(dest / f"source-{size}.png"))
            w.dialog.reject()
            w.switch(False)
            wait(lambda: not e.busy)
        e.shutdown()
        app.quit()


if __name__ == "__main__":
    capture()
