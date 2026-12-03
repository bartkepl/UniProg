"""Dialog "EEPROM programatora": read, comparison with the template, write (WF-04, WF-05,
TS-02; ADR 0017).

The write replaces the whole image: the Uniprog template with the serial number from the
dialog, or an image from a file that passes ``ft_eeprom.file_refusal``. The device thread
saves a backup before writing and verifies the write by reading back.
"""

from collections.abc import Callable, Iterable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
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
        self,
        serial: str,
        request_read: Callable[[], None],
        parent: QWidget | None = None,
        request_write: Callable[[bytes], None] | None = None,
        known_serials: Iterable[str] = (),
    ):
        super().__init__(parent)
        self.setWindowTitle(f"{texts.EEPROM_TITLE} — {serial}")
        self.resize(820, 560)
        self.serial = serial
        self.data: bytes | None = None
        self._request_read = request_read
        self._request_write = request_write
        self._known_serials = list(known_serials)
        self.writing = False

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

        self.serial_edit = QLineEdit()
        self.serial_edit.setMaxLength(8)
        self.serial_edit.setFixedWidth(110)
        self.write_button = QPushButton(texts.EEPROM_WRITE)
        self.write_file_button = QPushButton(texts.EEPROM_WRITE_FILE)
        self.write_button.clicked.connect(self.write_template)
        self.write_file_button.clicked.connect(self._write_file_interactive)
        write_row = QHBoxLayout()
        write_row.addWidget(QLabel(texts.EEPROM_SERIAL))
        write_row.addWidget(self.serial_edit)
        write_row.addWidget(self.write_button)
        write_row.addWidget(self.write_file_button)
        write_row.addStretch(1)
        self.write_status = QLabel("")
        self.write_status.setWordWrap(True)
        self.write_status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        layout = QVBoxLayout(self)
        layout.addWidget(self.summary)
        layout.addWidget(self.table, 1)
        layout.addLayout(write_row)
        layout.addWidget(self.write_status)
        layout.addLayout(buttons)
        self._update_write_buttons()

    def reread(self) -> None:
        self.summary.setText(texts.EEPROM_READING)
        self._request_read()

    def show_error(self, message: str) -> None:
        self.summary.setText(texts.EEPROM_READ_FAILED.format(message=message))

    def set_data(self, data: bytes) -> list[ft_eeprom.Check]:
        self.data = data
        self.save_button.setEnabled(True)
        config = ft_eeprom.decode(data)
        if not self.serial_edit.text():
            self.serial_edit.setText(
                config.serial
                if ft_eeprom.valid_serial(config.serial)
                else ft_eeprom.next_serial([*self._known_serials, config.serial])
            )
        self._update_write_buttons()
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

    # --- writing (WF-04) ----------------------------------------------------------------

    def _update_write_buttons(self) -> None:
        enabled = self._request_write is not None and self.data is not None and not self.writing
        self.write_button.setEnabled(enabled)
        self.write_file_button.setEnabled(enabled)
        self.serial_edit.setEnabled(enabled)

    def confirm(self, text: str) -> bool:
        answer = QMessageBox.question(self, texts.EEPROM_WRITE_TITLE, text)
        return answer == QMessageBox.StandardButton.Yes

    def write_template(self) -> bool:
        """Uniprog template with the serial number from the dialog; False when not sent."""
        serial = self.serial_edit.text().strip().upper()
        if not ft_eeprom.valid_serial(serial):
            self.write_status.setText(texts.EEPROM_SERIAL_INVALID)
            return False
        return self._write(ft_eeprom.build_image(serial))

    def write_file(self, path: Path) -> bool:
        data = path.read_bytes()
        reason = ft_eeprom.file_refusal(data)
        if reason:
            self.write_status.setText(texts.EEPROM_FILE_REFUSED.format(reason=reason))
            return False
        return self._write(data)

    def _write_file_interactive(self) -> None:
        name, _ = QFileDialog.getOpenFileName(
            self, texts.EEPROM_WRITE_FILE, "", texts.EEPROM_FILTER
        )
        if name:
            self.write_file(Path(name))

    def _write(self, image: bytes) -> bool:
        if self._request_write is None or self.writing:
            return False
        fields = ft_eeprom.changed_fields(self.data, image)
        text = texts.EEPROM_WRITE_CONFIRM.format(
            serial=self.serial, fields=", ".join(fields) or texts.EEPROM_NO_CHANGE
        )
        if not self.confirm(text):
            return False
        self.writing = True
        self._update_write_buttons()
        self.write_status.setText(texts.EEPROM_WRITING)
        self._request_write(image)
        return True

    def write_done(self, ok: bool, message: str, backup: str, data: bytes | None) -> None:
        self.writing = False
        if data is not None:
            self.set_data(data)
        if ok:
            self.write_status.setText(texts.EEPROM_WRITE_OK.format(backup=backup))
        elif backup:
            self.write_status.setText(
                texts.EEPROM_WRITE_FAILED_BACKUP.format(message=message, backup=backup)
            )
        else:
            self.write_status.setText(texts.EEPROM_WRITE_FAILED.format(message=message))
        self._update_write_buttons()
