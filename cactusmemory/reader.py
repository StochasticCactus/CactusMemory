import subprocess
import sys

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


def context(hit):
    p = hit.passage
    if p.cell:
        for i, ident, kind, body in notebook(hit.path):
            if i == p.cell and ident == p.cell_id:
                return body.splitlines(), 1
        raise ValueError("Cell unavailable")
    first = max(1, p.start - 200)
    lines = []
    with hit.path.open(encoding="utf-8-sig") as f:
        for i, line in enumerate(f, 1):
            if i > p.end + 200:
                break
            if i >= first:
                lines.append(line.rstrip("\n"))
    return lines, first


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
        try:
            if not current(hit.path, hit.stamp):
                raise ValueError
            if p.page:
                self.doc = QPdfDocument(self)
                if (
                    self.doc.load(str(hit.path)) != QPdfDocument.Error.None_
                    or self.doc.pageCount() < p.page
                ):
                    raise ValueError
                self.view = QPdfView()
                self.view.setDocument(self.doc)
                self.view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
                self.view.pageNavigator().jump(p.page - 1, QPointF(), 0)
            else:
                lines, first = context(hit)
                self.view = QPlainTextEdit()
                self.view.setReadOnly(True)
                self.view.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
                self.view.setPlainText(
                    "\n".join(f"{i:4}  {text}" for i, text in enumerate(lines, first))
                )
                doc = self.view.document()
                cursor = QTextCursor(doc.findBlockByNumber(p.end - first))
                cursor.movePosition(QTextCursor.EndOfBlock)
                cursor.setPosition(
                    doc.findBlockByNumber(p.start - first).position(),
                    QTextCursor.KeepAnchor,
                )
                self.view.setTextCursor(cursor)
                self.view.centerCursor()
            layout.addWidget(self.view, 1)
        except (OSError, ValueError, KeyError, IndexError):
            layout.addWidget(
                QLabel(
                    "Source changed or unavailable. Reconnect the folder and refresh."
                )
            )
            show.setEnabled(False)
