"""Single anchored field, one ranked list and a transient read-only source dialog."""

from functools import lru_cache

from PySide6.QtCore import QEvent, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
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
    QStyle,
    QStyledItemDelegate,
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


@lru_cache(maxsize=64)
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


class ResultDelegate(QStyledItemDelegate):
    """Paint visible rows only. No per-result layouts, stylesheets or widgets."""

    @staticmethod
    def actions(rect, hit):
        right = QRect(rect.right() - 69, rect.center().y() - 15, 58, 30)
        extra = right.translated(-66, 0) if hit.more else QRect()
        return right, extra

    def paint(self, painter, option, index):
        hit = index.data(Qt.UserRole)
        if hit is None:
            return
        painter.save()
        selected = bool(option.state & QStyle.State_Selected)
        pal = QApplication.palette()
        ink = (pal.highlightedText() if selected else pal.text()).color()
        dark = pal.base().color().lightness() < 100
        shade = (
            QColor(255, 255, 255, 40) if selected or dark else QColor(52, 69, 99, 16)
        )
        ref = ink if selected else QColor("#c2c8d6" if dark else "#59636f")
        rect = option.rect
        painter.setRenderHint(QPainter.Antialiasing)
        if selected:
            painter.setPen(Qt.NoPen)
            painter.setBrush(pal.highlight())
            painter.drawRoundedRect(rect, 12, 12)
        left = rect.left() + 12
        if rect.width() > 480:
            glyph = QRect(left, rect.center().y() - 18, 36, 36)
            painter.setPen(Qt.NoPen)
            painter.setBrush(shade)
            painter.drawRoundedRect(glyph, 8, 8)
            painter.drawPixmap(
                left + 7, glyph.top() + 7, icon(hit.kind, ink.name(), 22)
            )
            left += 48
        button, more = self.actions(rect, hit)
        font = QFont(option.font)
        font.setPixelSize(13)
        painter.setFont(font)
        for area, label in [(button, "Open"), (more, f"+{len(hit.more)}")]:
            if not area.isEmpty():
                painter.setPen(Qt.NoPen)
                painter.setBrush(shade)
                painter.drawRoundedRect(area, 8, 8)
                painter.setPen(ink)
                painter.drawText(area, Qt.AlignCenter, label)
        width = max(1, (more if hit.more else button).left() - left - 10)
        query = fold(hit.query)
        body = " ".join(hit.passage.body.split())
        offset = fold(body).find(query) if query else -1
        if offset > 32:
            body = "…" + body[offset - 26 :]
        for line, (text, size) in enumerate(
            [
                (hit.passage.title, 16),
                (body, 14),
                (f"{hit.match} · {hit.reference}", 12),
            ]
        ):
            font.setPixelSize(size)
            font.setBold(line == 0)
            painter.setFont(font)
            area = QRect(left, rect.top() + 9 + line * 23, width, 21)
            fm = painter.fontMetrics()
            text = fm.elidedText(
                text, Qt.ElideMiddle if line == 2 else Qt.ElideRight, width
            )
            if query and line != 2:
                plain = fold(text)
                pos = plain.find(query)
                if pos >= 0 and len(plain) == len(text):
                    x = left + fm.horizontalAdvance(text[:pos])
                    span = fm.horizontalAdvance(text[pos : pos + len(query)])
                    painter.fillRect(
                        x,
                        area.top(),
                        span,
                        area.height(),
                        QColor(255, 255, 255, 50)
                        if selected
                        else QColor(248, 182, 0, 65),
                    )
            painter.setPen(ref if line == 2 else ink)
            painter.drawText(
                area, Qt.AlignLeft | Qt.AlignVCenter | Qt.TextSingleLine, text
            )
        painter.restore()


class ResultList(QListWidget):
    """Keep the item hit target and the expand target distinct."""

    expand_requested = Signal(int)

    def __init__(self):
        super().__init__()
        self.setItemDelegate(ResultDelegate(self))
        self.setUniformItemSizes(True)
        self.pressed_more = None

    def mousePressEvent(self, event):
        self.pressed_more = None
        pos = event.position().toPoint()
        item = self.itemAt(pos)
        if event.button() == Qt.LeftButton and item:
            _, more = ResultDelegate.actions(
                self.visualItemRect(item), item.data(Qt.UserRole)
            )
            if more.contains(pos):
                self.pressed_more = item
                return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self.pressed_more is not None:
            item, self.pressed_more = self.pressed_more, None
            pos = event.position().toPoint()
            if event.button() == Qt.LeftButton and item is self.itemAt(pos):
                _, more = ResultDelegate.actions(
                    self.visualItemRect(item), item.data(Qt.UserRole)
                )
                if more.contains(pos):
                    self.expand_requested.emit(self.row(item))
            return
        super().mouseReleaseEvent(event)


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
        self.list = ResultList()
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.itemClicked.connect(self.open_hit)
        self.list.expand_requested.connect(self.expand)
        self.list.verticalScrollBar().sliderPressed.connect(self.keep_selection)
        self.list.viewport().installEventFilter(self)
        QShortcut(
            QKeySequence("Alt+Right"),
            self,
            activated=lambda: self.expand(self.list.currentRow()),
        )
        v.addWidget(self.list)
        self.footer = QLabel()
        self.footer.setObjectName("footer")
        v.addWidget(self.footer)
        self.theme()
        self.timer = QTimer(self, singleShot=True, interval=65)
        self.timer.timeout.connect(self.run)
        self.field.textChanged.connect(self.typed)
        self.field.returnPressed.connect(self.open_hit)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.focus_field)
        QShortcut(QKeySequence("Escape"), self, activated=self.escape)
        self.refining = False
        self.note = ""
        self.pending = False
        self.e.status.connect(self.status)
        self.e.results.connect(self.populate)
        self.e.preview.connect(self.preview)
        self.e.refined.connect(self.refined)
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
        self.list.viewport().update()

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
        if self.e.model.cache is None and not self.e.busy:
            self.e.model.reset_cache(True)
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
        self.e.model.reset_cache()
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
        if (
            event.type() in (QEvent.Wheel, QEvent.MouseButtonPress)
            and obj is self.list.viewport()
        ):
            self.keep_selection()
        if event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Down, Qt.Key_Up):
            if n := self.list.count():
                self.keep_selection()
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
            if self.pending or (self.refining and not n)
            else (
                f"{n} matching source" + ("s" if n != 1 else "")
                if n
                else "No matches · Try another phrase"
            )
        )
        notes = [
            state if q else "",
            "Checking meaning…" if self.refining else "",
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
        self.refining = False
        if self.dialog:
            self.dialog.reject()
        self.list.clear()
        self.pending = bool(self.field.text().strip())
        self.layout_panel()
        self.timer.stop()

    def typed(self, *args):
        self.e.invalidate()
        if not self.pending or not self.field.text().strip():
            self.reset_results()
        if self.pending:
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

    def preview(self, n, hits, candidates):
        self.populate(n, hits, refining=True)

    def refined(self, n, hits):
        if n != self.e.generation or self.dialog:
            return
        self.refining = False
        if hits is None:
            self.status("Using keywords · Check model in Settings")
        else:
            self.populate(n, hits)

    def keep_selection(self):
        if self.refining:
            self.e.invalidate()
            self.refining = False
            self.layout_panel()

    def populate(self, n, hits, refining=False):
        if n != self.e.generation or self.dialog:
            return
        self.refining = refining
        self.pending = False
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
        item.setData(Qt.UserRole, hit)
        item.setData(
            Qt.AccessibleTextRole, f"{hit.passage.title}, {hit.match}, {hit.reference}"
        )
        if hit.more:
            item.setToolTip("Alt+Right to show more matches")
        self.list.insertItem(index, item)

    def expand(self, index):
        item = self.list.item(index)
        if not item:
            return
        hit = item.data(Qt.UserRole)
        if not hit.more:
            return
        self.keep_selection()
        self.list.setCurrentRow(index)
        for i, extra in enumerate(hit.more[:30], 1):
            self.add(extra, index + i)
        hit.more = hit.more[30:]
        if not hit.more:
            item.setToolTip("")
        self.list.viewport().update()
        self.layout_panel()

    def open_hit(self, item=None):
        item = item or self.list.currentItem()
        if not item or self.dialog:
            return
        self.keep_selection()
        self.list.setCurrentItem(item)
        self.timer.stop()
        self.dialog = Reader(self, item.data(Qt.UserRole))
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
