"""Hex view dialog: read data, comparison with a file, saving BIN/HEX (WF-55)."""

from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from uniprog.errors import UniprogError
from uniprog.gui import texts
from uniprog.gui.widgets.hex_view import HexView
from uniprog.memories import compare, hexfile


class HexDialog(QDialog):
    def __init__(self, title: str, data: bytes, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(texts.HEX_TITLE.format(title=title))
        self.data = data
        self.ranges: list[compare.Difference] = []
        self.index = -1
        self.view = HexView()
        self.view.set_data(data)
        self.info = QLabel(texts.HEX_INFO.format(size=len(data)))
        self.compare_button = QPushButton(texts.HEX_COMPARE)
        self.prev_button = QPushButton(texts.HEX_PREV)
        self.next_button = QPushButton(texts.HEX_NEXT)
        save = QPushButton(texts.HEX_SAVE)
        close = QPushButton(texts.HEX_CLOSE)
        bar = QHBoxLayout()
        for button in (self.compare_button, self.prev_button, self.next_button):
            bar.addWidget(button)
        bar.addStretch(1)
        bar.addWidget(save)
        bar.addWidget(close)
        layout = QVBoxLayout(self)
        layout.addWidget(self.info)
        layout.addWidget(self.view, 1)
        layout.addLayout(bar)
        self.compare_button.clicked.connect(self._compare_interactive)
        self.prev_button.clicked.connect(lambda: self.step(-1))
        self.next_button.clicked.connect(lambda: self.step(1))
        save.clicked.connect(self._save_interactive)
        close.clicked.connect(self.accept)
        self._update_buttons()
        self.resize(820, 600)

    def compare_with(self, path: Path) -> int:
        image = hexfile.load(path)
        reference = bytearray(self.data)
        end = min(len(reference), image.base + len(image.data))
        reference[image.base : end] = image.data[: max(0, end - image.base)]
        self.ranges = compare.differences(self.data, bytes(reference))
        self.view.set_differences(self.ranges)
        count = compare.count_bytes(self.ranges)
        self.info.setText(
            texts.HEX_COMPARED.format(
                file=path.name, size=len(image.data), count=count, ranges=len(self.ranges)
            )
        )
        self.index = -1
        if self.ranges:
            self.step(1)
        self._update_buttons()
        return count

    def step(self, direction: int) -> None:
        if not self.ranges:
            return
        self.index = (self.index + direction) % len(self.ranges)
        current = self.ranges[self.index]
        self.view.show_address(current.start, current)
        self._update_buttons()

    def _update_buttons(self) -> None:
        enabled = bool(self.ranges)
        self.prev_button.setEnabled(enabled)
        self.next_button.setEnabled(enabled)

    def _compare_interactive(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, texts.HEX_COMPARE, "", texts.HEX_FILTER)
        if not name:
            return
        try:
            self.compare_with(Path(name))
        except (UniprogError, OSError) as exc:
            QMessageBox.warning(self, texts.HEX_COMPARE, str(exc))

    def _save_interactive(self) -> None:
        name, _ = QFileDialog.getSaveFileName(self, texts.HEX_SAVE, "odczyt.bin", texts.HEX_FILTER)
        if name:
            hexfile.save(Path(name), self.data)
