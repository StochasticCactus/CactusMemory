import os
import subprocess
import sys
import time
from threading import Event

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QFontDatabase, QTextCursor
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from .documents import DOCUMENTS, document_lines
from .extract import notebook
from .pdf import PdfPanel
from .store import current


def reveal(path):
    if sys.platform == "darwin":
        subprocess.Popen(["/usr/bin/open", "-R", str(path)])
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))


def destination(hit):
    """Use trusted installed applications with literal path arguments."""
    p = hit.passage
    path = str(hit.path)
    if p.page:
        options = [
            ("/usr/bin/okular", "--page", str(p.page), path),
            ("/usr/bin/evince", f"--page-index={p.page}", path),
        ]
    elif p.cell or hit.kind in DOCUMENTS:
        return None
    else:
        options = [
            ("/usr/bin/kate", "--line", str(p.start), path),
            ("/usr/bin/gedit", f"+{p.start}", path),
            ("/usr/bin/code", "--goto", f"{path}:{p.start}"),
            (
                "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code",
                "--goto",
                f"{path}:{p.start}",
            ),
        ]
    return next((cmd for cmd in options if os.access(cmd[0], os.X_OK)), None)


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

    if hit.kind in DOCUMENTS:
        return excerpt(document_lines(hit.path, hit.kind))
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
        self.actions = QPushButton("More")
        self.actions.setEnabled(False)
        self.menu = QMenu(self)
        self.actions.setMenu(self.menu)
        self.menu.addAction(
            "Copy path", lambda: QApplication.clipboard().setText(str(hit.path))
        )
        self.menu.addAction(
            "Copy passage", lambda: QApplication.clipboard().setText(p.body)
        )
        self.menu.addAction("Open with default application", self.external)
        if command := destination(hit):
            label = f"Open at page {p.page}" if p.page else f"Open at line {p.start}"
            self.menu.addAction(label, lambda: self.external(command))
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        for b in (copy, show, self.actions, close):
            b.setAutoDefault(False)
            top.addWidget(b)
        path = QLabel()
        path.setTextFormat(Qt.PlainText)
        path.setText(str(hit.path))
        path.setWordWrap(True)
        layout.addWidget(path)
        self.hit = hit
        self.reveal = show
        self.note = QLabel("Loading source…")
        self.note.setTextFormat(Qt.PlainText)
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.cancelled = Event()
        parent.e.loaded.connect(self.display)
        self.future = parent.e.sources.submit(
            load_source, hit, self.cancelled, parent.e
        )
        self.finished.connect(self.cancel)

    def external(self, command=None):
        path = self.hit.path
        try:
            if not current(path, self.hit.stamp):
                raise ValueError(
                    "Source changed or unavailable. Refresh before opening."
                )
            if command:
                subprocess.Popen(command)
            elif path.stat().st_mode & 0o111:
                raise ValueError(
                    "Executable file. Use Reveal or open at the line in an editor."
                )
            elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                raise OSError
            else:
                self.note.hide()
            return
        except ValueError as exc:
            self.note.setText(str(exc))
        except OSError:
            self.note.setText(
                "Could not launch a viewer. Check the default app or use Reveal."
            )
        self.note.show()

    def cancel(self, *args):
        if hasattr(self, "pdf"):
            self.pdf.remember()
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
        self.actions.setEnabled(True)
        p = self.hit.passage
        if p.page:
            self.doc = result
            self.doc.setParent(self)
            self.pdf = PdfPanel(self.doc, self.hit, self.parent().e)
            self.view = self.pdf.view
            self.layout().addWidget(self.pdf, 1)
            return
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
