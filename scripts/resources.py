"""Sample CPU and RSS in an actual Qt process with a disposable library."""

import tempfile
import time
from pathlib import Path

import psutil
from PySide6.QtCore import QEventLoop, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from cactusmemory.engine import Engine
from cactusmemory.window import Window


def run():
    proc = psutil.Process()
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)

    def phase(name, done):
        start = time.monotonic()
        proc.cpu_percent()
        peak = 0
        while not done():
            app.processEvents()
            time.sleep(0.01)
            peak = max(peak, proc.memory_info().rss)
            if time.monotonic() - start > 120:
                raise TimeoutError
        print(
            name,
            "seconds",
            round(time.monotonic() - start, 2),
            "cpu%",
            proc.cpu_percent(),
            "sampled peak MiB",
            round(peak / 2**20, 1),
            flush=True,
        )

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "docs"
        root.mkdir()
        for i in range(1500):
            (root / f"Lab{i}.md").write_text(
                "".join(f"# Test {i}-{j}\nentropy measurement {j}\n" for j in range(10))
            )
        e = Engine(Path(temp) / "profile")
        e.save(roots=[str(root)])
        w = Window(e)
        w.present()
        phase("index", lambda: not e.busy)
        for q in ["entropy", "measurement 4", "test 75", "measurement 30"]:
            w.field.setText(q)
            phase("search " + q, lambda: not w.pending)
        for background in (False, True):
            w.field.clear()
            e.apply(background=background)
            phase("reconcile", lambda: not e.busy)
            w.close()
            QTest.qWait(1000)
            idle = QEventLoop()
            timer = QTimer(singleShot=True, timerType=Qt.PreciseTimer)
            timer.timeout.connect(idle.quit)
            timer.start(10000)
            proc.cpu_percent()
            last = e.last_scan
            idle.exec()
            print(
                "idle 10s background",
                background,
                "cpu%",
                proc.cpu_percent(),
                "RSS MiB",
                round(proc.memory_info().rss / 2**20, 1),
                flush=True,
            )
            assert e.last_scan == last
            assert not e.busy
            w.present()
            phase("reopen", lambda: not e.busy)
        e.shutdown()
        app.quit()


if __name__ == "__main__":
    run()
