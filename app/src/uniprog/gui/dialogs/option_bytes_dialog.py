"""Dialog "Option bytes" (WF-23, ADR 0019): fields of the read option state, write.

Families with a field map show one editor per field; the others edit the option
register value. RDP bits are not editable. The write is confirmed with the list of
changed fields and verified by the job (read after write).
"""

from collections.abc import Callable

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from uniprog.gui import texts
from uniprog.tools import stm32_options
from uniprog.tools.stm32_options import OptionField, OptionState


class OptionBytesDialog(QDialog):
    def __init__(
        self,
        state: OptionState,
        family_id: str,
        family_name: str,
        request_write: Callable[[OptionState, int], bool],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{texts.OPTIONS_TITLE} — {family_name}")
        self.resize(760, 520)
        self.family_id = family_id
        self._request_write = request_write
        self.fields: tuple[OptionField, ...] = ()
        self.editors: list[QSpinBox] = []

        self.header = QLabel()
        self.header.setWordWrap(True)
        warning = QLabel(texts.OPTIONS_UNTESTED)
        warning.setWordWrap(True)
        warning.setStyleSheet("color: #ef6c00;")
        self.table = QTableWidget(0, len(texts.OPTIONS_COLUMNS))
        self.table.setHorizontalHeaderLabels(list(texts.OPTIONS_COLUMNS))
        self.table.verticalHeader().hide()
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(True)
        self.raw = QLineEdit()
        self.raw_label = QLabel(texts.OPTIONS_RAW)
        self.value_label = QLabel()
        self.write_button = QPushButton(texts.OPTIONS_WRITE)
        self.write_button.clicked.connect(self.write)
        close = QPushButton(texts.CLOSE)
        close.clicked.connect(self.accept)
        raw_row = QHBoxLayout()
        raw_row.addWidget(self.raw_label)
        raw_row.addWidget(self.raw, 1)
        buttons = QHBoxLayout()
        buttons.addWidget(self.value_label, 1)
        buttons.addWidget(self.write_button)
        buttons.addWidget(close)
        layout = QVBoxLayout(self)
        layout.addWidget(self.header)
        layout.addWidget(warning)
        layout.addWidget(self.table, 1)
        layout.addLayout(raw_row)
        layout.addLayout(buttons)
        self.raw.textChanged.connect(self._update_value)
        self.set_state(state)

    def set_state(self, state: OptionState) -> None:
        self.state = state
        self.fields = stm32_options.fields_for(state.driver, self.family_id)
        digits = state.width // 4
        rdp = f", RDP: {state.rdp}" if state.rdp else ""
        self.header.setText(
            texts.OPTIONS_HEADER.format(driver=state.driver, value=f"0x{state.value:0{digits}X}")
            + rdp
        )
        self.editors = []
        self.table.setRowCount(len(self.fields))
        for row, option in enumerate(self.fields):
            editor = QSpinBox()
            editor.setRange(0, min((1 << option.width) - 1, 0x7FFFFFFF))
            if option.width > 4:
                editor.setDisplayIntegerBase(16)
                editor.setPrefix("0x")
            editor.setValue(option.get(state.value))
            editor.valueChanged.connect(self._update_value)
            self.table.setItem(row, 0, QTableWidgetItem(option.name))
            self.table.setCellWidget(row, 1, editor)
            self.table.setItem(row, 2, QTableWidgetItem(option.description))
            self.editors.append(editor)
        mapped = bool(self.fields)
        self.table.setVisible(mapped)
        self.raw.setEnabled(not mapped)
        self.raw_label.setText(texts.OPTIONS_RAW if not mapped else texts.OPTIONS_RAW_MAPPED)
        self.raw.blockSignals(True)
        self.raw.setText(f"0x{state.value:0{digits}X}")
        self.raw.blockSignals(False)
        self._update_value()

    def value(self) -> int | None:
        """Requested option value; None when the register text is not a number."""
        if self.fields:
            value = self.state.value
            for option, editor in zip(self.fields, self.editors, strict=True):
                value = option.put(value, editor.value())
            return value
        try:
            return int(self.raw.text().strip().replace("_", ""), 0)
        except ValueError:
            return None

    def _update_value(self) -> None:
        value = self.value()
        if value is None:
            self.value_label.setText(texts.OPTIONS_BAD_VALUE)
            return
        digits = self.state.width // 4
        if self.fields:
            self.raw.blockSignals(True)
            self.raw.setText(f"0x{value:0{digits}X}")
            self.raw.blockSignals(False)
        changed = stm32_options.changes(self.state, value, self.fields)
        self.value_label.setText(
            texts.OPTIONS_VALUE.format(value=f"0x{value:0{digits}X}", count=len(changed))
        )

    def confirm(self, text: str) -> bool:
        answer = QMessageBox.question(self, texts.OPTIONS_WRITE_TITLE, text)
        return answer == QMessageBox.StandardButton.Yes

    def write(self) -> bool:
        value = self.value()
        if value is None:
            QMessageBox.warning(self, texts.OPTIONS_WRITE_TITLE, texts.OPTIONS_BAD_VALUE)
            return False
        reason = stm32_options.refusal(self.state, value)
        if reason:
            QMessageBox.warning(self, texts.OPTIONS_WRITE_TITLE, reason)
            return False
        rows = "".join(
            f"<li>{c.name}: 0x{c.old:X} → 0x{c.new:X}</li>"
            for c in stm32_options.changes(self.state, value, self.fields)
        )
        if not self.confirm(texts.OPTIONS_CONFIRM.format(changes=rows)):
            return False
        return self._request_write(self.state, value)
