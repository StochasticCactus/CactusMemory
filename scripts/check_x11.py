"""Use only under a disposable Xvfb display in CI."""

import subprocess
import tempfile
import time
from pathlib import Path

from PySide6.QtWidgets import QApplication

from cactusmemory.engine import Engine
from cactusmemory.shortcuts import X11, Shortcuts
from cactusmemory.window import Window

app = QApplication([])
app.setQuitOnLastWindowClosed(False)
with tempfile.TemporaryDirectory() as temp:
    engine = Engine(Path(temp))
    keys = Shortcuts(engine)
    w = Window(engine, keys)
    keys.show.connect(w.present)
    other = subprocess.Popen(["xmessage", "-title", "Fixture", "Testing activation"])
    try:
        wid = subprocess.check_output(
            ["xdotool", "search", "--sync", "--name", "Fixture"], timeout=10
        ).splitlines()[0]
        for binding, chord in [("Ctrl+J", "ctrl+j"), ("Alt+K", "alt+k")]:
            keys.set(binding)
            assert keys.binding and not keys.error
            w.close()
            subprocess.run(["xdotool", "windowfocus", wid, "key", chord], check=True)
            for _ in range(100):
                app.processEvents()
                if w.isVisible():
                    break
                time.sleep(0.02)
            assert w.isVisible()
        conflict = X11("Alt+N", lambda: None)
        keys.set("Alt+N")
        assert keys.error and engine.config["shortcut"] == "Alt+K"
        conflict.close()
        keys.close()
        X11("Alt+K", lambda: None).close()
    finally:
        other.terminate()
        other.wait()
        keys.close()
        engine.shutdown()
