"""Qt PDF tools. Always land on the citation, with an explicit way to resume."""

from hashlib import sha256

from PySide6.QtCore import QPointF, QSize, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtPdf import QPdfSearchModel
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


class PdfPanel(QWidget):
    def __init__(self, doc, hit, engine):
        super().__init__()
        self.doc = doc
        self.engine = engine
        self.key = sha256(hit.stamp.encode()).hexdigest()
        self.cited = hit.passage.page - 1
        self.view = QPdfView()
        self.view.setDocument(doc)
        self.view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        self.nav = self.view.pageNavigator()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        controls = QHBoxLayout()
        layout.addLayout(controls)

        def button(row, text, fn, toggle=False):
            b = QPushButton(text)
            b.setAutoDefault(False)
            b.setCheckable(toggle)
            b.clicked.connect(fn)
            row.addWidget(b)
            return b

        self.thumbs = QListView()
        self.thumbs.setFixedWidth(126)
        self.thumbs.setIconSize(QSize(76, 94))
        self.thumbs.setUniformItemSizes(True)
        self.thumbs.hide()
        self.thumbs.clicked.connect(lambda idx: self.jump(idx.row()))
        button(controls, "Pages", self.show_pages, True)
        self.page = QSpinBox()
        self.page.setAccessibleName("PDF page")
        self.page.setRange(1, doc.pageCount())
        self.page.setKeyboardTracking(False)
        self.page.setSuffix(f" / {doc.pageCount()}")
        self.page.valueChanged.connect(lambda n: self.jump(n - 1))
        controls.addWidget(self.page)
        button(controls, "Citation", lambda: self.jump(self.cited))
        last = engine.config.get("positions", {}).get(self.key)
        if last is not None and last != self.cited:
            button(controls, f"Resume {last + 1}", lambda: self.jump(last))
        controls.addStretch()
        button(controls, "−", lambda: self.zoom(0.8)).setAccessibleName("Zoom out")
        button(controls, "+", lambda: self.zoom(1.25)).setAccessibleName("Zoom in")
        button(
            controls, "Fit", lambda: self.view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        )
        button(controls, "Text", self.text_mode, True)

        find = QHBoxLayout()
        layout.addLayout(find)
        self.field = QLineEdit()
        self.field.setStyleSheet(
            "font-size:15px; padding:4px; background:palette(base); border:1px solid palette(midlight); border-radius:5px"
        )
        self.field.setPlaceholderText("Find in PDF")
        self.field.setAccessibleName("Find in PDF")
        self.field.setClearButtonEnabled(True)
        self.field.setMaxLength(512)
        find.addWidget(self.field, 1)
        self.count = QLabel()
        find.addWidget(self.count)
        self.prev = button(find, "Previous", lambda: self.step(-1))
        self.next = button(find, "Next", lambda: self.step(1))
        self.matches = QPdfSearchModel(self)
        self.matches.setDocument(doc)
        self.view.setSearchModel(self.matches)
        self.matches.countChanged.connect(self.update_count)
        self.delay = QTimer(self, singleShot=True, interval=180)
        self.delay.timeout.connect(self.find)
        self.field.textChanged.connect(lambda: self.delay.start())
        self.field.returnPressed.connect(lambda: self.step(1))
        QShortcut(QKeySequence.Find, self, activated=self.field.setFocus)
        self.index = None
        content = QHBoxLayout()
        layout.addLayout(content, 1)
        content.addWidget(self.thumbs)
        content.addWidget(self.view, 1)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.hide()
        content.addWidget(self.text, 1)
        self.nav.currentPageChanged.connect(self.sync)
        self.jump(self.cited)
        if hit.match == "Keyword":
            self.field.setText(" ".join(hit.query.split()))
        self.find()

    def show_pages(self, enabled):
        if enabled:
            self.thumbs.setModel(self.doc.pageModel())
            self.thumbs.setCurrentIndex(
                self.doc.pageModel().index(self.nav.currentPage(), 0)
            )
        self.thumbs.setVisible(enabled)

    def text_mode(self, enabled):
        self.text.setVisible(enabled)
        self.view.setVisible(not enabled)
        if enabled:
            self.sync(self.nav.currentPage())

    def zoom(self, scale):
        self.view.setZoomMode(QPdfView.ZoomMode.Custom)
        self.view.setZoomFactor(max(0.25, min(5.0, self.view.zoomFactor() * scale)))

    def jump(self, page):
        self.index = None
        self.view.setCurrentSearchResultIndex(-1)
        self.nav.jump(page, QPointF(), 0)
        self.sync(page)
        self.update_count()

    def sync(self, page):
        self.page.blockSignals(True)
        self.page.setValue(page + 1)
        self.page.blockSignals(False)
        if not self.thumbs.isHidden():
            self.thumbs.setCurrentIndex(self.doc.pageModel().index(page, 0))
        if not self.text.isHidden():
            self.text.setPlainText(self.doc.getAllText(page).text())

    def find(self):
        self.delay.stop()
        self.index = None
        self.view.setCurrentSearchResultIndex(-1)
        self.matches.setSearchString(self.field.text().strip())
        self.update_count()

    def update_count(self):
        total = self.matches.count()
        self.prev.setEnabled(total > 0)
        self.next.setEnabled(total > 0)
        self.count.setText(
            f"{self.index + 1} / {total}"
            if self.index is not None
            else ("1 match" if total == 1 else f"{total} matches")
        )

    def step(self, direction):
        if self.delay.isActive():
            self.find()
        total = self.matches.count()
        if not total:
            return
        if self.index is None:
            indices = range(total) if direction > 0 else reversed(range(total))
            page = self.nav.currentPage()
            self.index = next(
                (
                    i
                    for i in indices
                    if (self.matches.resultAtIndex(i).page() - page) * direction >= 0
                ),
                0 if direction > 0 else total - 1,
            )
        else:
            self.index = (self.index + direction) % total
        self.view.setCurrentSearchResultIndex(self.index)
        self.nav.jump(self.matches.resultAtIndex(self.index))
        self.update_count()

    def remember(self):
        page = self.nav.currentPage()
        if self.engine.restricting or page == self.cited or page < 0:
            return
        positions = self.engine.config.get("positions", {}).copy()
        positions.pop(self.key, None)
        positions[self.key] = page
        self.engine.save(positions=dict(list(positions.items())[-50:]))
