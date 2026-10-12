"""HexView: read-only hex/ASCII view with highlighted differences (WF-55).

Paints only the visible rows, so multi-megabyte memories stay responsive.
"""

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QFontDatabase, QFontMetrics, QPainter, QPaintEvent, QResizeEvent
from PySide6.QtWidgets import QAbstractScrollArea, QWidget

from uniprog.memories.compare import Difference

BYTES_PER_ROW = 16
DIFF_COLOR = QColor("#ef9a9a")
CURRENT_COLOR = QColor("#ffcc80")


class HexView(QAbstractScrollArea):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.data = b""
        self.base = 0
        self.diff_mask = bytearray()
        self.current: Difference | None = None
        self.verticalScrollBar().valueChanged.connect(self.viewport().update)

    def set_data(self, data: bytes, base: int = 0) -> None:
        self.data = data
        self.base = base
        self.diff_mask = bytearray()
        self.current = None
        self._update_scrollbar()
        self.viewport().update()

    def set_differences(self, ranges: list[Difference]) -> None:
        mask = bytearray(len(self.data))
        for item in ranges:
            start = max(0, item.start - self.base)
            end = min(len(mask), item.end - self.base)
            mask[start:end] = b"\x01" * max(0, end - start)
        self.diff_mask = mask
        self.viewport().update()

    def show_address(self, address: int, current: Difference | None = None) -> None:
        self.current = current
        row = max(0, (address - self.base) // BYTES_PER_ROW)
        bar = self.verticalScrollBar()
        if not bar.value() <= row < bar.value() + self._visible_rows() - 1:
            bar.setValue(max(0, row - 2))
        self.viewport().update()

    # --- geometry -----------------------------------------------------------------

    def _row_height(self) -> int:
        return QFontMetrics(self.font()).height()

    def _visible_rows(self) -> int:
        return max(1, self.viewport().height() // max(1, self._row_height()))

    def _rows(self) -> int:
        return (len(self.data) + BYTES_PER_ROW - 1) // BYTES_PER_ROW

    def _update_scrollbar(self) -> None:
        bar = self.verticalScrollBar()
        bar.setRange(0, max(0, self._rows() - self._visible_rows()))
        bar.setPageStep(self._visible_rows())

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._update_scrollbar()

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(self.font())
        return QSize(metrics.horizontalAdvance("0" * 80) + 30, metrics.height() * 24)

    # --- painting -----------------------------------------------------------------

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self.viewport())
        metrics = QFontMetrics(self.font())
        char = metrics.horizontalAdvance("0")
        height = metrics.height()
        text_color = self.palette().color(self.foregroundRole())
        first = self.verticalScrollBar().value()
        hex_x = char * 10
        ascii_x = hex_x + char * (BYTES_PER_ROW * 3 + 1)
        current = self.current
        for screen_row in range(self._visible_rows() + 1):
            row = first + screen_row
            offset = row * BYTES_PER_ROW
            if offset >= len(self.data):
                break
            y = screen_row * height
            painter.setPen(text_color)
            painter.drawText(
                QRect(0, y, hex_x, height),
                Qt.AlignmentFlag.AlignLeft,
                f"{self.base + offset:08X}",
            )
            chunk = self.data[offset : offset + BYTES_PER_ROW]
            for i, value in enumerate(chunk):
                index = offset + i
                address = self.base + index
                cell = QRect(hex_x + i * char * 3, y, char * 2, height)
                ascii_cell = QRect(ascii_x + i * char, y, char, height)
                if self.diff_mask and index < len(self.diff_mask) and self.diff_mask[index]:
                    in_current = current is not None and current.start <= address < current.end
                    color = CURRENT_COLOR if in_current else DIFF_COLOR
                    painter.fillRect(cell.adjusted(-1, 0, 1, 0), color)
                    painter.fillRect(ascii_cell, color)
                painter.setPen(text_color)
                painter.drawText(cell, Qt.AlignmentFlag.AlignLeft, f"{value:02X}")
                printable = chr(value) if 32 <= value < 127 else "."
                painter.drawText(ascii_cell, Qt.AlignmentFlag.AlignLeft, printable)
        painter.end()
