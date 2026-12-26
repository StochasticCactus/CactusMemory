"""Qt owns lifecycle. Keyword results never queue behind inference."""

import json
import shutil
import sqlite3
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

from . import store
from .extract import DEFAULT_FORMATS
from .filters import FilterError
from .inference import DesktopModel
from .meaning import FILES, InstallProgress, install, install_error
from .search import refine, search


def sample(base):
    root = base / "examples"
    root.mkdir(exist_ok=True)
    for name, body in {
        "Entropy.md": "# Entropy and multiplicity\nThe entropy of an isolated system cannot decrease.\nS = k ln Ω",
        "Aula 07.md": "# Termodinâmica\nA entropia de Gibbs é uma média sobre microestados.\nGibbs entropy",
        "theory.tex": r"\section{Helmholtz free energy}"
        + "\n% T is temperature and S is entropy\nF = U - TS",
        "integration.py": "def integrate_simpson(y, h):\n    return h * (y[0] + 4*y[1] + y[2]) / 3\n",
        "information.ipynb": json.dumps(
            {
                "nbformat": 4,
                "nbformat_minor": 5,
                "metadata": {},
                "cells": [
                    {
                        "cell_type": "code",
                        "id": "entropy",
                        "execution_count": None,
                        "metadata": {},
                        "outputs": [],
                        "source": [
                            "def entropy(p):\n",
                            "    return -sum(x * log(x) for x in p if x)",
                        ],
                    }
                ],
            }
        ),
    }.items():
        if not (root / name).exists():
            (root / name).write_text(body)
    return str(root)


class Engine(QObject):
    status = Signal(str)
    results = Signal(int, object)
    preview = Signal(int, object, object)
    refined = Signal(int, object)
    search_error = Signal(int, str)
    statistics = Signal(object, str)
    loaded = Signal(object, object)
    finished = Signal(object)
    changed = Signal()
    updated = Signal()
    restricted = Signal()
    scanned = Signal(object, object)
    transfer = Signal(object)
    install_changed = Signal()

    def __init__(self, base):
        super().__init__()
        self.base = base
        base.mkdir(exist_ok=True, parents=True, mode=0o700)
        base.chmod(0o700)
        self.settings = base / "settings.json"
        self.config = dict(
            roots=[],
            sample=False,
            background=False,
            paused=False,
            pending_clear=[],
            patterns=[],
            formats=list(DEFAULT_FORMATS),
            meaning=False,
            shortcut="",
        )
        if self.settings.exists():
            self.config.update(json.loads(self.settings.read_text()))
        self.model = DesktopModel(base / "e5")
        self.model.reset_cache(True)
        self.problems = []
        self.install_progress = InstallProgress("")
        self.install_source = None
        self.install_queued = False
        self.install_failed = False
        self.transfer.connect(self._progress)
        self.visible = self.busy = self.pending = self.installing = self.closed = False
        self.cancel = threading.Event()
        self.writer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="index")
        self.reader = ThreadPoolExecutor(max_workers=1, thread_name_prefix="search")
        self.sources = ThreadPoolExecutor(max_workers=1, thread_name_prefix="source")
        self.semantic = ThreadPoolExecutor(max_workers=1, thread_name_prefix="meaning")
        self.refinement = None
        self.queued = None
        self.settle = QTimer(self, singleShot=True, interval=180)
        self.settle.timeout.connect(self.run_semantic)
        self.preview.connect(self.schedule_semantic)
        self.generation = 0
        self.future = None
        self.watcher = QFileSystemWatcher(self)
        self.debounce = QTimer(self, singleShot=True, interval=800)
        self.debounce.timeout.connect(self.refresh)
        self.watcher.directoryChanged.connect(self.schedule)
        self.watcher.fileChanged.connect(self.schedule)
        self.heartbeat = QTimer(self, interval=30000)
        self.heartbeat.timeout.connect(self.check_wake)
        self.last_check = time.time()
        self.last_scan = self.last_check
        self.heartbeat.start()
        self.finished.connect(self.done)
        self.scanned.connect(self.observe)
        self.maintenance = deque()
        self.restricting = 0
        self.policy_failed = False
        for name in ("library.db", "sample.db"):
            store.init(base / name)
        if (
            self.config["patterns"]
            or self.config.get("prune_pending")
            or set(self.config["formats"]) != set(DEFAULT_FORMATS)
        ):
            self.enforce_policy()

    @property
    def db(self):
        return self.base / ("sample.db" if self.config["sample"] else "library.db")

    @property
    def active(self):
        return (
            (self.visible or self.config["background"])
            and not self.config["paused"]
            and not self.closed
        )

    def save(self, **changes):
        if "sample" in changes or changes.get("meaning") is False:
            self.invalidate()
            self.model.reset_cache(self.visible and not self.busy)
        self.config.update(changes)
        tmp = self.settings.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.config))
        tmp.replace(self.settings)
        self.changed.emit()

    def check_wake(self):
        now = time.time()
        if self.active and (
            abs(now - self.last_check) > 50 or now - self.last_scan > 1800
        ):
            self.refresh()
        self.last_check = now
        if self.model.session is not None and time.monotonic() - self.model.last > 120:
            self.semantic.submit(self.model.release, 120)

    def schedule(self, *args):
        if self.active:
            self.debounce.start()

    def unwatch(self):
        paths = self.watcher.directories() + self.watcher.files()
        if paths:
            self.watcher.removePaths(paths)
        self.debounce.stop()

    def apply(self, **changes):
        if "patterns" in changes or "formats" in changes:
            changes["prune_pending"] = True
            changes["positions"] = {}
        if changes:
            self.save(**changes)
        if changes.get("meaning") is False:
            self.semantic.submit(self.model.release)
        if "patterns" in changes or "formats" in changes:
            self.enforce_policy()
        self.unwatch()
        if not self.installing:
            self.cancel.set()
        self.pending = False
        if self.active:
            self.refresh()
        elif self.config["paused"]:
            self.status.emit("Indexing paused")
        else:
            self.status.emit("")

    def restrict(self):
        self.invalidate()
        self.restricting += 1
        self.problems = []
        self.restricted.emit()

    def enforce_policy(self):
        self.restrict()
        patterns = self.config["patterns"]
        formats = self.config["formats"]
        roots = self.config["roots"]
        pending_clear = self.config["pending_clear"]

        def run(stop):
            for name, selected in [
                ("library.db", roots),
                ("sample.db", [str(self.base / "examples")]),
            ]:
                with closing(store.connect(self.base / name)) as con:
                    if name in pending_clear:
                        store.forget(con)
                    else:
                        store.prune(con, selected, patterns, formats)
            return set(), []

        self.when_idle(
            lambda: self.start(run, "Applying exclusions…", restricted=True),
            cancel_install=False,
        )

    def refresh(self):
        if not self.active:
            return
        if self.busy:
            self.pending = True
            return
        config = self.config.copy()
        roots = [sample(self.base)] if config["sample"] else config["roots"]
        db = self.db

        def run(stop):
            with closing(store.connect(db)) as con:
                # Drop superseded nested roots, including files now excluded by
                # the parent. Unavailable configured roots remain searchable.
                for row in con.execute("SELECT DISTINCT root FROM files").fetchall():
                    if row[0] not in roots:
                        store.forget(con, row[0])
                last_update = 0.0

                def report(message):
                    nonlocal last_update
                    now = time.monotonic()
                    if now - last_update >= 0.12 and not stop():
                        self.status.emit(message)
                        last_update = now

                watched, issues = store.reconcile(
                    con,
                    roots,
                    config["patterns"],
                    stop,
                    report,
                    config["formats"],
                )
                if stop():
                    raise store.Cancelled
                if config["meaning"] and not stop():
                    self.scanned.emit(stop, watched)
                    self.updated.emit()
                    try:
                        self.model.fill(con, lambda: stop() or self.pending, report)
                    except (OSError, ValueError, RuntimeError):
                        issues.append("Model unavailable. Reinstall in Settings.")
                return watched, issues

        self.last_scan = time.time()
        self.start(run, "Checking folders…")

    def start(self, task, message, restricted=False):
        self.restricted_job = restricted
        self.model.reset_cache()
        self.busy = True
        self.cancel = threading.Event()
        stop = self.cancel.is_set
        is_install = self.installing
        self.status.emit(message)

        def run():
            try:
                result = task(stop)
                # A completed rename is authoritative even if Cancel was
                # pressed while its completion event was in flight.
                self.finished.emit(
                    result if is_install or restricted or not stop() else None
                )
            except store.Cancelled:
                self.finished.emit(None)
            except Exception as exc:
                if is_install:
                    self.finished.emit(
                        None
                        if stop()
                        else install_error(exc, local=self.install_source is not None)
                    )
                    return
                if isinstance(exc, PermissionError):
                    reason = "Access denied. Check folder and profile permissions."
                elif getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_FULL:
                    reason = "Index storage is full. Free space and refresh."
                elif isinstance(exc, sqlite3.Error):
                    reason = "Cannot update the index. Check disk access and restart."
                elif isinstance(exc, ValueError):
                    reason = "Check your exclusion patterns and apply them again."
                else:
                    reason = "Index update failed. Check access and disk space, then refresh."
                self.finished.emit((set(), [reason]))

        self.writer.submit(run)

    def observe(self, stop, watched):
        if not self.active or stop() or not watched:
            return
        old = set(self.watcher.files() + self.watcher.directories())
        if old - watched:
            self.watcher.removePaths(list(old - watched))
        if watched - old and self.watcher.addPaths(list(watched - old)):
            self.problems.append("Some paths cannot be watched. Use Refresh.")

    def done(self, result):
        self.busy = False
        self.model.reset_cache(self.visible)
        if self.closed:
            return
        if self.restricted_job:
            self.restricting -= 1
            if result is None or result[1]:
                self.policy_failed = True
            if not self.restricting and not self.policy_failed:
                self.save(prune_pending=False, pending_clear=[])
        if self.installing:
            self.installing = False
            if result is True:
                self.save(meaning=True)
                self.pending = True
                message = "Search by meaning · Model verified and installed."
            else:
                self.install_failed = bool(result)
                message = result or "Model installation cancelled."
            self.install_progress = InstallProgress(message)
            self.install_changed.emit()
            result = None
        if result is not None:
            watched, self.problems = result
            self.observe(lambda: False, watched)
        if self.policy_failed:
            self.status.emit("Cleanup failed · Check disk access and restart")
        elif self.config["paused"]:
            self.status.emit("Indexing paused")
        else:
            message = f"{len(self.problems)} issues · Settings" if self.problems else ""
            self.status.emit(message)
        self.changed.emit()
        self.updated.emit()
        if self.maintenance:
            self.maintenance.popleft()()
        elif self.install_queued:
            self._begin_install()
        elif self.pending:
            self.pending = False
            self.refresh()

    def when_idle(self, action, cancel_install=True):
        if self.busy:
            if cancel_install or not self.installing:
                self.cancel.set()
            self.maintenance.append(action)
        else:
            action()

    def clear(self, root=None):
        db = self.db
        self.unwatch()
        self.pending = False
        self.restrict()
        if root:
            self.save(
                positions={},
                roots=[p for p in self.config["roots"] if p != root],
                prune_pending=True,
            )
        else:
            self.save(
                positions={},
                paused=True,
                pending_clear=[*self.config["pending_clear"], db.name],
                prune_pending=True,
            )

        def run(stop):
            with closing(store.connect(db)) as con:
                store.forget(con, root)
            return set(), []

        def begin():
            self.pending = bool(root)
            self.start(run, "Removing index entries…", restricted=True)

        self.when_idle(begin)

    @property
    def installing_or_queued(self):
        return self.installing or self.install_queued

    def _progress(self, progress):
        if self.installing and not self.cancel.is_set():
            self.install_progress = progress
            self.install_changed.emit()
            self.status.emit(progress.summary)

    def install(self, source=None):
        if self.installing_or_queued:
            return
        self.install_failed = False
        self.install_source = source
        if self.busy:
            self.install_queued = True
            self.install_progress = InstallProgress(
                "Waiting for the current task to stop…"
            )
            self.install_changed.emit()
            self.cancel.set()
            self.pending = True
        else:
            self._begin_install()

    def _begin_install(self):
        self.install_queued = False
        self.installing = True
        source = self.install_source

        def run(stop):
            install(self.model.folder, source, stop, self.transfer.emit)
            self.model.release()
            return True

        message = "Opening model files…" if source else "Connecting to Hugging Face…"
        self.install_progress = InstallProgress(message)
        self.start(run, message)
        self.install_changed.emit()

    def cancel_install(self):
        if self.install_queued:
            self.install_queued = False
            self.install_progress = InstallProgress("Model installation cancelled.")
        elif self.installing:
            self.cancel.set()
            self.install_progress = InstallProgress(
                "Cancelling… Waiting for the current network operation to finish."
            )
            self.status.emit(self.install_progress.message)
        self.install_changed.emit()

    def remove_model(self):
        self.install_progress = InstallProgress("")
        self.install_failed = False
        self.save(meaning=False)
        self.invalidate()

        def run(stop):
            self.model.release()
            if self.model.folder.exists():
                shutil.rmtree(self.model.folder)
            for db in ("library.db", "sample.db"):
                with closing(store.connect(self.base / db)) as con, con:
                    con.execute("DELETE FROM vectors")
            return set(), []

        self.when_idle(lambda: self.start(run, "Removing model…"))

    def invalidate(self):
        self.generation += 1
        self.settle.stop()
        self.queued = None
        for future in (self.future, self.refinement):
            if future:
                future.cancel()

    def find(self, q):
        self.invalidate()
        n = self.generation
        if self.restricting or self.policy_failed:
            if self.policy_failed:
                self.status.emit("Cleanup failed · Check disk access and restart")
            self.results.emit(n, [])
            return
        db = self.db
        model = self.model if self.config["meaning"] else None

        def stopped():
            return n != self.generation or self.closed

        def run():
            try:
                with closing(store.connect(db)) as con:
                    deferred = []
                    hits = search(con, q, model, stopped, defer=deferred.append)
                if not stopped():
                    if deferred:
                        self.preview.emit(n, hits, deferred[0])
                    else:
                        self.results.emit(n, hits)
            except FilterError as error:
                self.search_error.emit(n, str(error))
            except Exception:
                if not stopped():
                    self.search_error.emit(
                        n, "Search failed · Check disk access and refresh in Settings"
                    )

        self.future = self.reader.submit(run)

    def schedule_semantic(self, n, hits, candidates):
        if n == self.generation and not self.closed:
            self.queued = (n, self.db, candidates)
            self.settle.start()

    def run_semantic(self):
        if not self.queued:
            return
        n, db, candidates = self.queued
        self.queued = None

        def stopped():
            return n != self.generation or self.closed

        def run():
            try:
                with closing(store.connect(db)) as con:
                    hits = refine(con, candidates, self.model, stopped)
            except Exception:
                # Preserve the keyword results even if the optional model fails.
                hits = None
            if not stopped():
                self.refined.emit(n, hits)

        self.refinement = self.semantic.submit(run)

    def request_statistics(self):
        db = self.db

        def run():
            try:
                with closing(store.connect(db)) as con:
                    summary = store.statistics(con)
                size = sum(
                    (self.model.folder / name).stat().st_size
                    for name in FILES
                    if (self.model.folder / name).is_file()
                )
                summary += f"\nModel on disk · {size / 1e6:.1f} MB"
            except OSError:
                summary = "Model storage unavailable. Check access and refresh."
            except sqlite3.Error:
                summary = "Cannot read index statistics. Check disk access."
            self.statistics.emit(db, summary)

        self.reader.submit(run)

    def shutdown(self):
        self.closed = True
        self.heartbeat.stop()
        self.unwatch()
        self.cancel.set()
        self.invalidate()
        self.writer.shutdown(cancel_futures=True)
        self.reader.shutdown(cancel_futures=True)
        self.semantic.shutdown(cancel_futures=True)
        self.sources.shutdown(cancel_futures=True)
        self.model.release()
