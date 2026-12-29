"""Launcher and single-instance activation, including desktops with custom keybindings."""

import argparse
import os
import sys
import tempfile
import uuid
from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QFileSystemWatcher,
    QLockFile,
    QObject,
    QSize,
    QStandardPaths,
)
from PySide6.QtWidgets import QApplication

from . import launcher
from .engine import Engine
from .shortcuts import Shortcuts
from .window import Window


class Instance(QObject):
    def __init__(self, base):
        super().__init__()
        self.lock = QLockFile(str(base / "instance.lock"))
        self.lock.setStaleLockTime(0)
        self.path = base / "activate"
        self.owner = self.lock.tryLock(0)
        if not self.owner:
            self.path.write_text(uuid.uuid4().hex)
        else:
            self.path.touch()
            self.listener = QFileSystemWatcher([str(self.path)], self)

    def start(self, window):
        self.win = window
        self.listener.fileChanged.connect(lambda *_: window.present())
        QApplication.instance().installEventFilter(self)

    def close(self):
        if self.owner:
            QApplication.instance().removeEventFilter(self)
            self.listener.removePath(str(self.path))
            self.lock.unlock()
            self.owner = False

    def eventFilter(self, obj, event):
        if event.type() == QEvent.ApplicationActivate and not self.win.isVisible():
            self.win.present()
        return False


def smoke_download(engine):
    """Explicit opt-in network check in a disposable packaged test profile."""
    from PySide6.QtCore import QEventLoop, QTimer

    loop = QEventLoop()
    seen = []

    def observe():
        state = engine.install_progress
        if engine.installing_or_queued:
            if state.received and (not seen or state.percentage >= seen[-1] + 20):
                print(state.summary, flush=True)
                seen.append(state.percentage)
        else:
            loop.quit()

    engine.install_changed.connect(observe)
    timeout = QTimer(singleShot=True, interval=300_000)
    timeout.timeout.connect(engine.cancel_install)
    timeout.start()
    engine.install()
    loop.exec()
    engine.install_changed.disconnect(observe)
    if not engine.config["meaning"] or len(seen) < 2:
        raise RuntimeError(engine.install_progress.message)
    return engine.model.folder


def smoke(window, pdf, model, download=False):
    # Exercise extraction, the frozen SQLite build and the real results view.
    import shutil

    from PySide6.QtPdf import QPdfDocument

    from . import store
    from .inference import DesktopModel
    from .meaning import tls_context
    from .search import search

    if os.getenv("QT_QPA_PLATFORM") == "wayland":
        from .portal import Portal
        from .shortcuts import backend

        if QApplication.platformName() != "wayland" or backend() is not Portal:
            raise RuntimeError("Native Wayland or portal selection failed")
        print("Native Qt Wayland and portal selection verified", flush=True)
    # Exercise SSL initialization inside the frozen runtime even offline.
    tls_context()
    root = window.e.base / "fixture"
    root.mkdir()
    shutil.copyfile(pdf, root / "smoke.pdf")
    (root / "note.md").write_text("# Smoke test\nCactusMemory validation")
    with store.connect(window.e.db) as con:
        store.reconcile(con, [root])
        hits = search(con, "validation")
        if (
            not hits
            or con.execute("SELECT COUNT(*) FROM files WHERE issue!=''").fetchone()[0]
        ):
            raise RuntimeError("Packaged indexing failed")
    if download:
        model = smoke_download(window.e)
    window.e.save(roots=[str(root)], paused=download)
    window.present()
    window.field.setText("validation")
    window.populate(window.e.generation, hits)
    QApplication.processEvents()
    if window.list.count() != 1:
        raise RuntimeError("Results failed")
    if not window.isVisible():
        raise RuntimeError("Window failed")
    doc = QPdfDocument(window)
    if (
        doc.load(pdf) != QPdfDocument.Error.None_
        or doc.render(0, QSize(240, 320)).isNull()
    ):
        raise RuntimeError("PDF failed")
    if model:
        worker = DesktopModel(Path(model))
        try:
            if worker.encode(["entropy"]).shape != (1, 384):
                raise RuntimeError("E5 failed")
        finally:
            worker.release()
    window.e.shutdown()
    print("CactusMemory smoke passed", flush=True)


def main():
    os.umask(0o077)
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    parser = argparse.ArgumentParser()
    parser.set_defaults(remove_launcher=False)
    if sys.platform == "linux" and not getattr(sys, "frozen", False):
        parser.add_argument(
            "--remove-launcher",
            action="store_true",
            help="Remove this environment's automatic applications menu entry before uninstalling",
        )
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--smoke", metavar="PDF")
    parser.add_argument("--model", metavar="FOLDER")
    parser.add_argument(
        "--smoke-download",
        action="store_true",
        help="Download and verify E5 in the temporary smoke-test profile",
    )
    args = parser.parse_args()
    if args.smoke_download and (not args.smoke or args.model):
        parser.error("Use --smoke-download with --smoke PDF and without --model")
    if args.remove_launcher:
        try:
            launcher.register(remove=True)
        except (OSError, ValueError) as error:
            parser.error(f"Could not remove the desktop launcher: {error}")
        return 0
    app = QApplication([sys.argv[0]])
    app.setApplicationName("CactusMemory")
    app.setDesktopFileName("org.cactusmemory.CactusMemory")
    app.setQuitOnLastWindowClosed(False)
    if args.smoke:
        with tempfile.TemporaryDirectory() as folder:
            smoke(
                Window(Engine(Path(folder).resolve())),
                args.smoke,
                args.model,
                args.smoke_download,
            )
        return 0
    if app.platformName() in ("xcb", "wayland", "wayland-egl"):
        try:
            launcher.register()
        except (OSError, ValueError) as error:
            print(f"Could not register the desktop launcher: {error}", file=sys.stderr)
    base = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    base = base.resolve()
    instance = Instance(base)
    if not instance.owner:
        return 0
    engine = Engine(base)
    keys = Shortcuts(engine)
    win = Window(engine, keys)
    instance.start(win)
    keys.show.connect(win.present)
    if engine.config["shortcut"]:
        keys.set(engine.config["shortcut"])
    app.aboutToQuit.connect(keys.close)
    app.aboutToQuit.connect(engine.shutdown)
    app.aboutToQuit.connect(instance.close)
    win.present()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
