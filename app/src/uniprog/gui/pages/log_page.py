"""Tab "Log": program messages and tool output (doc/app/interfejs.md 4)."""

import os
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtGui import QFontDatabase, QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from uniprog.gui import texts
from uniprog.storage import paths

LEVELS = {"debug": 0, "info": 1, "warning": 2, "error": 3}
MAX_LINES = 20000


@dataclass(frozen=True)
class Entry:
    source: str
    text: str
    level: str

    def format(self) -> str:
        marker = {"warning": "⚠ ", "error": "✖ "}.get(self.level, "")
        return f"[{self.source}] {marker}{self.text}"


class LogPage(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.entries: list[Entry] = []
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setMaximumBlockCount(MAX_LINES)
        self.view.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.filter = QComboBox()
        for label, level in texts.LOG_FILTERS:
            self.filter.addItem(label, level)
        self.filter.setCurrentIndex(1)
        copy = QPushButton(texts.LOG_COPY)
        save = QPushButton(texts.LOG_SAVE)
        clear = QPushButton(texts.LOG_CLEAR)
        folder = QPushButton(texts.LOG_FOLDER)
        bar = QHBoxLayout()
        bar.addWidget(self.filter)
        bar.addStretch(1)
        for button in (copy, save, clear, folder):
            bar.addWidget(button)
        layout = QVBoxLayout(self)
        layout.addLayout(bar)
        layout.addWidget(self.view, 1)
        self.filter.currentIndexChanged.connect(self._refilter)
        copy.clicked.connect(self._copy)
        save.clicked.connect(self._save_interactive)
        clear.clicked.connect(self.clear)
        folder.clicked.connect(self._open_folder)

    def _min_level(self) -> int:
        return LEVELS.get(str(self.filter.currentData()), 1)

    def add(self, source: str, text: str, level: str = "info") -> None:
        entry = Entry(source, text, level)
        self.entries.append(entry)
        if len(self.entries) > MAX_LINES:
            del self.entries[: len(self.entries) - MAX_LINES]
        if LEVELS.get(level, 1) >= self._min_level():
            self.view.appendPlainText(entry.format())

    def visible_text(self) -> str:
        return self.view.toPlainText()

    def clear(self) -> None:
        self.entries.clear()
        self.view.clear()

    def _refilter(self) -> None:
        minimum = self._min_level()
        self.view.setPlainText(
            "\n".join(e.format() for e in self.entries if LEVELS.get(e.level, 1) >= minimum)
        )

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self.visible_text())

    def save(self, path: Path) -> None:
        path.write_text("\n".join(e.format() for e in self.entries) + "\n", encoding="utf-8")

    def _save_interactive(self) -> None:
        name, _ = QFileDialog.getSaveFileName(self, texts.LOG_SAVE, "uniprog-log.txt", "*.txt")
        if name:
            self.save(Path(name))

    def _open_folder(self) -> None:
        folder = paths.logs_dir()
        folder.mkdir(parents=True, exist_ok=True)
        if hasattr(os, "startfile"):
            os.startfile(folder)
