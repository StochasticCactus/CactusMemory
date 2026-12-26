import subprocess
import sys
import time
from threading import Event

from PySide6.QtCore import QPointF, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QFontDatabase, QTextCursor
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from .extract import notebook
from .store import current


def reveal(path):
    if sys.platform == "darwin":
        subprocess.Popen(["/usr/bin/open", "-R", str(path)])
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))


def context(hit, stop):
    p = hit.passage
    first = max(1, p.start - 200)

    def excerpt(lines):
        result = []
        for i, line in enumerate(lines, 1):
            if i % 8192 == 0:
                # Yield the GIL to Qt callbacks during long runs of cached reads.
                time.sleep(0.001)
            if stop():
                return None
            if i > p.end + 200:
                break
            if i >= first:
                line = line.rstrip("\n")
                if len(line) > 2000:
                    # Bound Qt layout work even for a single minified line.
                    pos = line.find(p.body) if i == p.start else 0
                    left = max(0, pos - 200)
                    line = ("…" if left else "") + line[left : left + 2000] + "…"
                result.append(f"{i:4}  {line}")
        return "\n".join(result), first

    if p.cell:
        for i, ident, kind, body in notebook(hit.path):
            if stop():
                return None
            if i == p.cell and ident == p.cell_id:
                return excerpt(body.splitlines())
        raise ValueError("Cell unavailable")
    with hit.path.open(encoding="utf-8-sig") as f:
        return excerpt(f)


def load_source(hit, cancelled, engine):
    """Only move a fully loaded PDF to the GUI thread. Never touch widgets here."""
    result = None
    try:
        if not current(hit.path, hit.stamp):
            raise ValueError
        if hit.passage.page:
            result = QPdfDocument(None)
            if (
                result.load(str(hit.path)) != QPdfDocument.Error.None_
                or result.pageCount() < hit.passage.page
            ):
                raise ValueError
        else:
            result = context(hit, cancelled.is_set)
        if cancelled.is_set() or engine.closed:
            return
        if not current(hit.path, hit.stamp):
            raise ValueError
        if hit.passage.page:
            result.moveToThread(engine.thread())
    except Exception:
        result = None
    engine.loaded.emit(cancelled, result)


class Reader(QDialog):
    def __init__(self, parent, hit):
        super().__init__(parent)
        self.setWindowTitle("CactusMemory · Read only")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(
            parent.width(), min(650, parent.screen().availableGeometry().height() - 80)
        )
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        layout.addLayout(top)
        p = hit.passage
        top.addWidget(QLabel(f"{hit.kind} · {p.location}"), 1)
        copy = QPushButton("Copy reference")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(hit.reference))
        show = QPushButton("Reveal")
        show.clicked.connect(lambda: reveal(hit.path))
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        for b in (copy, show, close):
            top.addWidget(b)
        path = QLabel()
        path.setTextFormat(Qt.PlainText)
        path.setText(str(hit.path))
        path.setWordWrap(True)
        layout.addWidget(path)
        self.hit = hit
        self.reveal = show
        self.note = QLabel("Loading source…")
        layout.addWidget(self.note)
        self.cancelled = Event()
        parent.e.loaded.connect(self.display)
        self.future = parent.e.sources.submit(
            load_source, hit, self.cancelled, parent.e
        )
        self.finished.connect(self.cancel)

    def cancel(self, *args):
        self.cancelled.set()
        self.future.cancel()

    def display(self, token, result):
        if token is not self.cancelled or token.is_set():
            return
        if result is None:
            self.note.setText(
                "Source changed or unavailable. Reconnect the folder and refresh."
            )
            self.reveal.setEnabled(False)
            return
        self.note.hide()
        p = self.hit.passage
        if p.page:
            self.doc = result
            self.doc.setParent(self)
            self.view = QPdfView()
            self.view.setDocument(self.doc)
            self.view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
            self.view.pageNavigator().jump(p.page - 1, QPointF(), 0)
        else:
            text, first = result
            self.view = QPlainTextEdit()
            self.view.setReadOnly(True)
            self.view.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
            self.view.setPlainText(text)
            doc = self.view.document()
            cursor = QTextCursor(doc.findBlockByNumber(p.end - first))
            cursor.movePosition(QTextCursor.EndOfBlock)
            cursor.setPosition(
                doc.findBlockByNumber(p.start - first).position(),
                QTextCursor.KeepAnchor,
            )
            self.view.setTextCursor(cursor)
            self.view.centerCursor()
        self.layout().addWidget(self.view, 1)
