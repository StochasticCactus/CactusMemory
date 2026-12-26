"""Single anchored field, one ranked list and a transient read-only source dialog."""

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QCursor,
    QIcon,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .extract import fold
from .reader import Reader

GLYPHS = {
    "search": "M17 17l5 5 M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0",
    "settings": "M3 7h3m6 0h9M3 17h9m6 0h3 M12 7a3 3 0 1 1-6 0 3 3 0 1 1 6 0 M18 17a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    "PDF": "M5 2h9l5 5v15H5z M13 2v6h6M8 13h8m-8 4h6",
    "code": "M7 7l-5 5 5 5m10-10 5 5-5 5M14 4l-4 16",
    "Jupyter": "M6 3h14v18H6z M3 7h5M3 12h5M3 17h5M12 8h5",
    "Markdown": "M4 4h16v16H4z M8 9h8m-8 4h6",
    "LaTeX": "M5 5h14M12 5v14M9 19h6",
}


def icon(kind, color, size):
    shape = GLYPHS.get(kind, GLYPHS["code"])
    svg = f'<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="{shape}" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pix = QPixmap(size * 2, size * 2)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pix.setDevicePixelRatio(2)
    return pix


class Elided(QLabel):
    def __init__(self, text, middle=False, query=""):
        super().__init__()
        self.full = text
        self.query = fold(query.strip('"'))
        self.selected = False
        self.mode = Qt.ElideMiddle if middle else Qt.ElideRight
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setAccessibleName(text)

    def resizeEvent(self, event):
        self.setText(self.fontMetrics().elidedText(self.full, self.mode, self.width()))

    def paintEvent(self, event):
        # Paint only a verified occurrence in the elided plain text.
        text = self.text()
        offset = fold(text).find(self.query)
        if self.query and offset >= 0 and len(fold(text)) == len(text):
            fm = self.fontMetrics()
            start = fm.horizontalAdvance(text[:offset])
            width = fm.horizontalAdvance(text[offset : offset + len(self.query)])
            painter = QPainter(self)
            painter.setPen(Qt.NoPen)
            painter.setBrush(
                QColor(255, 255, 255, 50) if self.selected else QColor(248, 182, 0, 65)
            )
            painter.drawRoundedRect(start, 0, width, self.height(), 3, 3)
            painter.end()
        super().paintEvent(event)


class Row(QFrame):
    def __init__(self, win, hit):
        super().__init__()
        self.hit = hit
        self.win = win
        self.setObjectName("row")
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 8, 12, 8)
        h.setSpacing(12)
        self.symbol = QLabel(self)
        self.symbol.setVisible(win.width() > 530)
        self.symbol.setAlignment(Qt.AlignCenter)
        self.symbol.setFixedSize(36, 36)
        self.symbol.setObjectName("glyph")
        if win.width() > 530:
            h.addWidget(self.symbol)
        v = QVBoxLayout()
        v.setSpacing(2)
        h.addLayout(v, 1)
        p = hit.passage
        body = " ".join(p.body.split())
        offset = fold(body).find(fold(hit.query))
        if offset > 32:
            body = "…" + body[offset - 26 :]
        for text, size, bold in [
            (p.title, 16, True),
            (body, 14, False),
            (f"{hit.match} · {hit.reference}", 12, False),
        ]:
            label = Elided(text, size == 12, hit.query if size != 12 else "")
            font = label.font()
            font.setPixelSize(size)
            font.setBold(bold)
            label.setFont(font)
            if size == 12:
                label.setObjectName("ref")
            v.addWidget(label)
        if hit.more:
            self.more = extra = QPushButton(f"+{len(hit.more)}")
            extra.setToolTip("More matches in this file")
            extra.clicked.connect(lambda: win.expand(self))
            h.addWidget(extra)
        self.button = QPushButton("Open")
        self.button.setAccessibleName("Open " + p.title)
        self.button.clicked.connect(lambda: win.open_hit(self))
        h.addWidget(self.button)
        self.select(False)

    def select(self, selected):
        pal = QApplication.palette()
        ink = (pal.highlightedText() if selected else pal.text()).color().name()
        bg = pal.highlight().color().name() if selected else "transparent"
        shade = (
            "rgba(255,255,255,40)"
            if selected or pal.base().color().lightness() < 100
            else "rgba(52,69,99,16)"
        )
        for field in self.findChildren(Elided):
            field.selected = selected
            field.update()
        ref = (
            ink
            if selected
            else ("#59636f" if pal.base().color().lightness() > 128 else "#c2c8d6")
        )
        self.symbol.setPixmap(icon(self.hit.kind, ink, 22))
        self.setStyleSheet(f"""QFrame#row {{background:{bg};border-radius:12px}}
            QLabel, QPushButton {{background:transparent;color:{ink};border:0}}
            QLabel#ref {{color:{ref}}}
            QLabel#glyph, QPushButton {{background:{shade};border-radius:8px}}
            QPushButton {{padding:6px 10px;font-size:13px}}
            QPushButton:focus, QPushButton:hover {{border:1px solid {ink};padding:5px 9px}}""")


class Window(QWidget):
    def __init__(self, engine, shortcuts=None):
        super().__init__()
        self.e = engine
        self.shortcuts = shortcuts
        self.dialog = None
        self.setWindowTitle("CactusMemory")
        self.setWindowFlags(
            Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setObjectName("window")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 20)
        self.panel = QFrame()
        self.panel.setObjectName("panel")
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(26)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(15, 30, 60, 65))
        self.panel.setGraphicsEffect(shadow)
        outer.addWidget(self.panel)
        v = QVBoxLayout(self.panel)
        v.setSpacing(0)
        v.setContentsMargins(1, 1, 1, 1)
        bar = QHBoxLayout()
        bar.setContentsMargins(21, 15, 17, 15)
        bar.setSpacing(14)
        self.lens = QLabel()
        bar.addWidget(self.lens)
        self.field = QLineEdit()
        self.field.setPlaceholderText("Search your library")
        self.field.setAccessibleName("Search your library")
        self.field.setToolTip(
            'Try "free energy" type:pdf, lang:python -path:old, ext:tex, '
            "code:true, after:2026-01-01 or before:2026-06-01"
        )
        self.field.setMaxLength(512)
        self.field.setClearButtonEnabled(True)
        self.field.installEventFilter(self)
        bar.addWidget(self.field, 1)
        self.prefs = QPushButton()
        self.prefs.setAccessibleName("Settings")
        self.prefs.setToolTip("Settings")
        self.prefs.setIconSize(QSize(22, 22))
        self.prefs.clicked.connect(self.settings)
        bar.addWidget(self.prefs)
        v.addLayout(bar)
        self.welcome = QWidget()
        start = QVBoxLayout(self.welcome)
        start.setContentsMargins(22, 5, 22, 20)
        intro = QLabel("Indexing happens on this computer. Your files stay here.")
        intro.setWordWrap(True)
        start.addWidget(intro)
        line = QHBoxLayout()
        for text, action in [
            ("Choose folders", self.choose),
            ("Try sample library", lambda: self.switch(True)),
        ]:
            b = QPushButton(text)
            b.clicked.connect(action)
            line.addWidget(b)
        start.addLayout(line)
        v.addWidget(self.welcome)
        self.message = QLabel()
        self.message.setTextFormat(Qt.PlainText)
        self.message.setObjectName("status")
        v.addWidget(self.message)
        self.list = QListWidget()
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.currentRowChanged.connect(self.select)
        self.list.itemClicked.connect(
            lambda item: self.open_hit(self.list.itemWidget(item))
        )
        v.addWidget(self.list)
        self.footer = QLabel()
        self.footer.setObjectName("footer")
        v.addWidget(self.footer)
        self.theme()
        self.timer = QTimer(self, singleShot=True, interval=110)
        self.timer.timeout.connect(self.run)
        self.field.textChanged.connect(self.typed)
        self.field.returnPressed.connect(self.open_hit)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.focus_field)
        QShortcut(QKeySequence("Escape"), self, activated=self.escape)
        self.note = ""
        self.previous = None
        self.pending = False
        self.e.status.connect(self.status)
        self.e.results.connect(self.populate)
        self.e.search_error.connect(self.show_error)
        self.e.updated.connect(self.retry)
        self.e.restricted.connect(self.reset_results)
        self.e.changed.connect(self.layout_panel)
        QApplication.instance().paletteChanged.connect(self.theme)

    def theme(self, *args):
        color = QApplication.palette().text().color().name()
        self.lens.setPixmap(icon("search", color, 25))
        self.prefs.setIcon(QIcon(icon("settings", color, 22)))
        self.setStyleSheet("""QFrame#panel {background:palette(base); border:1px solid palette(midlight); border-radius:21px}
            QLineEdit {background:transparent; border:none; font-size:24px; color:palette(text)}
            QListWidget {background:transparent; border:0; padding:2px 8px 5px}
            QListWidget::item:selected {background:transparent}
            QLabel {color:palette(text)}
            QLabel#status,QLabel#footer {border-top:1px solid palette(midlight);font-size:13px;padding:10px 20px}
            QPushButton {padding:7px 10px;border-radius:8px;background:palette(alternate-base);color:palette(text)}
            QPushButton:hover,QPushButton:focus {background:palette(highlight);color:palette(highlighted-text)}""")
        for i in range(self.list.count()):
            self.list.itemWidget(self.list.item(i)).select(i == self.list.currentRow())

    def present(self, width=732):
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        rect = screen.availableGeometry()
        self.setFixedWidth(min(width, rect.width() - 8))
        self.available = int(rect.height() * 0.70)
        self.layout_panel()
        self.move(
            rect.center().x() - self.width() // 2, rect.y() + int(rect.height() * 0.16)
        )
        self.show()
        self.raise_()
        self.activateWindow()
        self.focus_field()
        self.e.visible = True
        self.e.refresh()
        self.retry()

    def focus_field(self):
        self.field.setFocus()
        self.field.selectAll()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.windowHandle().startSystemMove()

    def closeEvent(self, event):
        event.ignore()
        self.hide()
        self.e.visible = False
        self.e.invalidate()
        self.timer.stop()
        if not self.e.config["background"]:
            self.e.apply()

    def escape(self):
        if self.field.text():
            self.field.clear()
            self.focus_field()
        else:
            self.close()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Down, Qt.Key_Up):
            if n := self.list.count():
                self.list.setCurrentRow(
                    (self.list.currentRow() + (1 if event.key() == Qt.Key_Down else -1))
                    % n
                )
            return True
        return super().eventFilter(obj, event)

    def status(self, note):
        self.note = note
        self.layout_panel()

    def layout_panel(self):
        cfg = self.e.config
        q = bool(self.field.text().strip())
        first = not q and not (cfg["roots"] or cfg["sample"])
        self.welcome.setVisible(first)
        n = self.list.count()
        state = (
            "Searching…"
            if self.pending
            else (
                f"{n} matching source" + ("s" if n != 1 else "")
                if n
                else "No matches · Try another phrase"
            )
        )
        notes = [
            state if q else "",
            "Sample library" if cfg["sample"] else "",
            self.note,
        ]
        text = "   ·   ".join(filter(bool, notes))
        self.message.setText(
            self.message.fontMetrics().elidedText(
                text, Qt.ElideRight, max(100, self.width() - 80)
            )
        )
        self.message.setVisible(
            bool(text) and (not first or self.e.installing_or_queued)
        )
        self.list.setVisible(q and n > 0)
        self.footer.setVisible(q)
        mode = "In background" if cfg["background"] else "While open"
        self.footer.setText(
            "↑ ↓  Select     ·     Enter  Open     ·     Esc  Clear      " + mode
        )
        self.list.setFixedHeight(
            min(max(82, getattr(self, "available", 550) - 190), n * 85 + 8)
        )
        self.panel.layout().invalidate()
        self.panel.layout().activate()
        self.setFixedHeight(self.panel.layout().sizeHint().height() + 36)

    def reset_results(self):
        if self.dialog:
            self.dialog.reject()
        self.previous = None
        self.list.clear()
        self.pending = bool(self.field.text().strip())
        self.layout_panel()
        self.timer.stop()

    def typed(self, *args):
        self.e.invalidate()
        self.reset_results()
        self.timer.start()

    def retry(self):
        if self.isVisible() and self.field.text().strip() and not self.dialog:
            self.timer.start()

    def run(self):
        if self.field.text().strip() and self.isVisible() and not self.dialog:
            self.e.find(self.field.text())

    def show_error(self, n, message):
        if n == self.e.generation:
            self.populate(n, [])
            self.message.setText(message)

    def populate(self, n, hits):
        if n != self.e.generation or self.dialog:
            return
        self.pending = False
        self.previous = None
        self.list.clear()
        for hit in hits:
            self.add(hit, self.list.count())
        if hits:
            self.list.setCurrentRow(0)
            self.list.scrollToTop()
        self.layout_panel()

    def add(self, hit, index):
        item = QListWidgetItem()
        item.setSizeHint(QSize(0, 85))
        self.list.insertItem(index, item)
        self.list.setItemWidget(item, Row(self, hit))

    def select(self, index):
        if self.previous:
            self.previous.select(False)
        self.previous = (
            self.list.itemWidget(self.list.item(index)) if index >= 0 else None
        )
        if self.previous:
            self.previous.select(True)

    def row_index(self, row):
        return next(
            i
            for i in range(self.list.count())
            if self.list.itemWidget(self.list.item(i)) is row
        )

    def expand(self, row):
        index = self.row_index(row)
        self.list.setCurrentRow(index)
        for i, hit in enumerate(row.hit.more[:30], 1):
            self.add(hit, index + i)
        row.hit.more = row.hit.more[30:]
        row.more.setText(f"+{len(row.hit.more)}")
        row.more.setVisible(bool(row.hit.more))
        self.layout_panel()

    def open_hit(self, row=None):
        row = row or self.previous
        if not row or self.dialog:
            return
        self.list.setCurrentRow(self.row_index(row))
        self.timer.stop()
        self.dialog = Reader(self, row.hit)
        self.dialog.finished.connect(self.back)
        self.dialog.open()

    def back(self, *args):
        self.dialog = None
        self.field.setFocus()

    def switch(self, sample):
        self.field.clear()
        self.e.apply(sample=sample, paused=False)

    def choose(self):
        path = QFileDialog.getExistingDirectory(self, "Choose a folder")
        if path:
            from pathlib import Path

            folder = Path(path).resolve()
            roots = self.e.config["roots"]
            if not any(folder.is_relative_to(p) for p in roots):
                roots = [p for p in roots if not Path(p).is_relative_to(folder)] + [
                    str(folder)
                ]
            self.e.save(roots=roots)
            self.switch(False)

    def settings(self):
        from .settings import Settings

        dlg = Settings(self)
        dlg.exec()
        self.field.setFocus()
