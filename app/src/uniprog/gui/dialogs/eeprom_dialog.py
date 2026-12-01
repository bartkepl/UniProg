"""Dialog "EEPROM programatora": read, comparison with the template (WF-04, WF-05, TS-02).

Read-only in this version: writing the EEPROM follows after verification on hardware
(doc/app/plan.md, M5).
"""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from uniprog.gui import texts
from uniprog.hw import ft_eeprom

OK_COLOR = QColor("#2e7d32")
FAIL_COLOR = QColor("#c62828")
WARN_COLOR = QColor("#ef6c00")


class EepromDialog(QDialog):
    def __init__(
        self, serial: str, request_read: Callable[[], None], parent: QWidget | None = None
    ):
        super().__init__(parent)
        self.setWindowTitle(f"{texts.EEPROM_TITLE} — {serial}")
        self.resize(820, 560)
        self.serial = serial
        self.data: bytes | None = None
        self._request_read = request_read

        self.summary = QLabel(texts.EEPROM_READING)
        self.summary.setWordWrap(True)
        self.table = QTableWidget(0, len(texts.EEPROM_COLUMNS))
        self.table.setHorizontalHeaderLabels(list(texts.EEPROM_COLUMNS))
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        header = self.table.horizontalHeader()
        for column in range(len(texts.EEPROM_COLUMNS)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(True)

        self.reread_button = QPushButton(texts.EEPROM_REREAD)
        self.save_button = QPushButton(texts.EEPROM_SAVE)
        self.save_button.setEnabled(False)
        close = QPushButton(texts.CLOSE)
        self.reread_button.clicked.connect(self.reread)
        self.save_button.clicked.connect(self._save_interactive)
        close.clicked.connect(self.accept)
        buttons = QHBoxLayout()
        buttons.addWidget(self.reread_button)
        buttons.addWidget(self.save_button)
        buttons.addStretch(1)
        buttons.addWidget(close)

        layout = QVBoxLayout(self)
        layout.addWidget(self.summary)
        layout.addWidget(self.table, 1)
        layout.addLayout(buttons)

    def reread(self) -> None:
        self.summary.setText(texts.EEPROM_READING)
        self._request_read()

    def show_error(self, message: str) -> None:
        self.summary.setText(texts.EEPROM_READ_FAILED.format(message=message))

    def set_data(self, data: bytes) -> list[ft_eeprom.Check]:
        self.data = data
        self.save_button.setEnabled(True)
        config = ft_eeprom.decode(data)
        checks = ft_eeprom.compare(config)
        if config.blank:
            self.summary.setText(texts.EEPROM_BLANK)
        elif ft_eeprom.all_ok(checks):
            self.summary.setText(texts.EEPROM_ALL_OK)
        else:
            self.summary.setText(texts.EEPROM_MISMATCH)
        self.table.setRowCount(len(checks))
        for row, check in enumerate(checks):
            if check.ok:
                mark, color = texts.EEPROM_MARK_OK, OK_COLOR
            elif check.critical:
                mark, color = texts.EEPROM_MARK_FAIL, FAIL_COLOR
            else:
                mark, color = texts.EEPROM_MARK_WARN, WARN_COLOR
            for column, value in enumerate(
                (check.field, check.where, check.expected, check.actual, mark)
            ):
                item = QTableWidgetItem(value)
                if column >= 3:
                    item.setForeground(color)
                self.table.setItem(row, column, item)
        return checks

    def save(self, path: Path) -> None:
        if self.data is not None:
            path.write_bytes(self.data)

    def _save_interactive(self) -> None:
        name, _ = QFileDialog.getSaveFileName(
            self, texts.EEPROM_SAVE, f"eeprom-{self.serial}.bin", texts.EEPROM_FILTER
        )
        if name:
            self.save(Path(name))
