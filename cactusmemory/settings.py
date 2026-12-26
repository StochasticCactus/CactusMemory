from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .extract import FORMATS


class Settings(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.setWindowTitle("CactusMemory settings")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(
            min(win.width(), 570),
            min(690, win.screen().availableGeometry().height() - 60),
        )
        self.win = win
        self.e = e = win.e
        cfg = e.config
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        outer.addWidget(scroll)
        page = QWidget()
        scroll.setWidget(page)
        v = QVBoxLayout(page)
        v.setSpacing(10)

        def row():
            h = QHBoxLayout()
            v.addLayout(h)
            return h

        def button(layout, text, fn):
            b = QPushButton(text)
            b.setAutoDefault(False)
            b.clicked.connect(fn)
            layout.addWidget(b)
            return b

        def label(text):
            info = QLabel()
            info.setTextFormat(Qt.PlainText)
            info.setWordWrap(True)
            info.setText(text)
            v.addWidget(info)
            return info

        label(
            "Folders · The private local index contains extracted text. Forgetting a folder or clearing the index leaves originals intact."
        )
        self.folders = QListWidget()
        self.folders.setFixedHeight(75)
        v.addWidget(self.folders)
        h = row()
        button(h, "Add folder", win.choose)
        button(h, "Forget folder", self.forget)
        self.sample = button(h, "", lambda: win.switch(not cfg["sample"]))
        self.patterns = QLineEdit(", ".join(cfg["patterns"]))
        self.patterns.setStyleSheet(
            "font-size:14px; padding:4px; background:palette(base); border:1px solid palette(midlight); border-radius:5px"
        )
        self.patterns.setPlaceholderText("Exclude patterns, e.g. drafts/, *.tmp.md")
        h = row()
        h.addWidget(self.patterns)
        button(h, "Apply exclusions", self.exclude)
        h = row()
        mode = QComboBox()
        mode.addItems(["While open", "In background"])
        mode.setCurrentIndex(int(cfg["background"]))
        mode.currentIndexChanged.connect(lambda i: e.apply(background=bool(i)))
        h.addWidget(mode)
        self.pause = button(h, "", lambda: e.apply(paused=not cfg["paused"]))
        button(h, "Refresh", e.refresh)
        button(h, "Clear index", self.clear)
        self.status = label(win.note)
        e.status.connect(self.index_status)
        self.stats = label("")
        e.statistics.connect(self.show_statistics)
        e.updated.connect(self.refresh_statistics)
        e.restricted.connect(self.stats.clear)
        self.refresh_statistics()
        self.issues = label("")
        self.issues.setTextInteractionFlags(Qt.TextSelectableByMouse)
        label(
            "File formats · Unchecking a format removes its cached results from both libraries when applied."
        )
        grid = QGridLayout()
        v.addLayout(grid)
        self.formats = {}
        for i, (name, extensions) in enumerate(FORMATS.items()):
            box = QCheckBox(name)
            box.setToolTip(extensions)
            box.setChecked(name in cfg["formats"])
            grid.addWidget(box, i // 3, i % 3)
            self.formats[name] = box
        self.apply_formats = button(row(), "Apply formats", self.select_formats)
        label(
            "Global shortcut · Choose a modifier and a letter, digit or space. Avoid input source and accessibility shortcuts."
        )
        h = row()
        self.key = QKeySequenceEdit(QKeySequence(cfg["shortcut"]))
        self.key.setMaximumSequenceLength(1)
        h.addWidget(self.key)
        button(h, "Register", self.register)
        button(h, "Remove", self.remove)
        feedback = label(
            win.shortcuts.error
            or "You can also assign cactusmemory --show in desktop settings."
        )
        win.shortcuts.message.connect(feedback.setText)
        self.meaning = QCheckBox("Search by meaning")
        self.meaning.clicked.connect(self.toggle)
        v.addWidget(self.meaning)
        label(
            "Multilingual E5 small · 488 MB download and local storage, plus about 115 MB per 100,000 passages. After installation, search works offline."
        )
        h = row()
        self.local = button(h, "Install from folder", self.local_model)
        self.delete = button(h, "Remove model", e.remove_model)
        v.addStretch()
        # Keep download status and cancellation outside the scrolling preferences.
        self.install_note = QLabel()
        self.install_note.setWordWrap(True)
        self.install_note.setTextFormat(Qt.PlainText)
        outer.addWidget(self.install_note)
        self.bar = QProgressBar()
        self.bar.setAccessibleName("Search by meaning installation")
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(10)
        outer.addWidget(self.bar)
        footer = QHBoxLayout()
        outer.addLayout(footer)
        button(footer, "Quit CactusMemory", QApplication.quit)
        footer.addStretch()
        self.cancel = button(footer, "Cancel install", e.cancel_install)
        self.retry = button(footer, "Retry download", lambda: e.install())
        button(footer, "Done", self.accept)
        e.changed.connect(self.update_state)
        e.install_changed.connect(self.sync_model)
        self.update_state()

    def select_formats(self):
        self.e.apply(
            formats=[name for name, box in self.formats.items() if box.isChecked()]
        )

    def refresh_statistics(self):
        if not self.e.closed and not self.e.restricting and not self.e.policy_failed:
            self.e.request_statistics()

    def show_statistics(self, db, summary):
        if db == self.e.db and not self.e.restricting and not self.e.policy_failed:
            self.stats.setText(summary)

    def register(self):
        if not self.key.keySequence().isEmpty():
            self.win.shortcuts.set(
                self.key.keySequence().toString(QKeySequence.PortableText)
            )

    def remove(self):
        self.key.clear()
        self.win.shortcuts.set("")

    def exclude(self):
        patterns = [s.strip() for s in self.patterns.text().split(",") if s.strip()]
        self.e.apply(patterns=patterns)

    def index_status(self, note):
        self.status.setText("" if self.e.installing_or_queued else note)

    def sync_model(self):
        e = self.e
        active = e.installing_or_queued
        progress = e.install_progress
        self.install_note.setText(progress.summary)
        self.install_note.setVisible(bool(progress.message))
        self.bar.setVisible(active)
        if active:
            self.status.clear()
            if progress.received:
                self.bar.setRange(0, 100)
                self.bar.setValue(progress.percentage)
            else:
                self.bar.setRange(0, 0)
        self.meaning.setChecked(e.config["meaning"])
        self.cancel.setVisible(active)
        self.cancel.setEnabled(not (e.installing and e.cancel.is_set()))
        self.retry.setVisible(e.install_failed and e.install_source is None)
        self.delete.setVisible(e.model.folder.exists() and not active)
        self.local.setEnabled(not active)
        self.meaning.setEnabled(not active)

    def update_state(self):
        cfg = self.e.config
        self.folders.clear()
        self.folders.addItems(cfg["roots"])
        self.pause.setText("Resume" if cfg["paused"] else "Pause")
        self.sample.setText("My library" if cfg["sample"] else "Try sample")
        self.issues.setText("\n".join(self.e.problems))
        self.issues.setVisible(bool(self.e.problems))
        self.sync_model()

    def forget(self):
        item = self.folders.currentItem()
        if (
            item
            and QMessageBox.question(
                self, "Forget folder", "Remove this folder from the local index?"
            )
            == QMessageBox.Yes
        ):
            if self.e.config["sample"]:
                self.win.switch(False)
            self.e.clear(item.text())

    def clear(self):
        if (
            QMessageBox.question(
                self,
                "Clear index",
                "Clear this index and pause until you select Resume?",
            )
            == QMessageBox.Yes
        ):
            self.e.clear()

    def local_model(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select folder with tokenizer.json and onnx/model.onnx"
        )
        if folder:
            self.e.install(Path(folder))

    def toggle(self, checked):
        if checked and not self.e.model.folder.exists():
            self.meaning.setChecked(False)
            if (
                QMessageBox.question(
                    self,
                    "Install Search by meaning",
                    "Download 488 MB of verified E5 files from Hugging Face? No library data is sent.",
                )
                == QMessageBox.Yes
            ):
                self.e.install()
        else:
            self.e.apply(meaning=checked)
            self.e.updated.emit()
