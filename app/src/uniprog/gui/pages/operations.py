"""Tab "Operacje" for tool engines: OpenOCD and openFPGALoader (doc/app/interfejs.md 3)."""

from pathlib import Path
from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from uniprog.core import interlocks, operations
from uniprog.core.uart import TERMINAL_BAUDS
from uniprog.errors import ProfileError
from uniprog.gui import texts
from uniprog.targets.connectors import CONNECTORS
from uniprog.targets.model import Family, Profile
from uniprog.tools import openocd

TOOL_ENGINES = ("openocd", "openfpgaloader", "flashrom")
MEMORY_ENGINES = ("i2c-builtin", "spi-builtin")
UART_ENGINES = ("stm32-uart", "esptool", "updi", "msp430-bsl")
ENGINES = TOOL_ENGINES + MEMORY_ENGINES + UART_ENGINES
FILE_DIALOG_ENGINES = TOOL_ENGINES + UART_ENGINES
"""Engines whose "read" asks for the output file first (no hex view)."""


class OperationsPage(QWidget):
    run_requested = Signal(object)
    """Emitted with an ``OperationRequest`` after the user confirmed the operation."""
    values_changed = Signal()
    engine_selected = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.profile: Profile | None = None
        self.family: Family | None = None
        self.connector = ""
        self.engine = ""
        self.preset_name = ""
        self._ready = False
        self._busy = False
        self._lines: int | None = None
        self._acknowledged: set[tuple[str, str]] = set()
        self.buttons: dict[str, QPushButton] = {}

        self.info = QLabel()
        self.info.setWordWrap(True)
        self.file_edit = QLineEdit()
        self.file_edit.setPlaceholderText(texts.OP_FILE_HINT)
        file_button = QPushButton(texts.OP_BROWSE)
        file_row = QHBoxLayout()
        file_row.addWidget(self.file_edit, 1)
        file_row.addWidget(file_button)
        self.address_edit = QLineEdit()
        self.address_edit.setPlaceholderText("0x08000000")
        self.cfg_edit = QLineEdit()
        self.cfg_edit.setPlaceholderText(texts.OP_TARGET_CFG_HINT)
        cfg_button = QPushButton(texts.OP_BROWSE)
        self.cfg_row = QWidget()
        cfg_row = QHBoxLayout(self.cfg_row)
        cfg_row.setContentsMargins(0, 0, 0, 0)
        cfg_row.addWidget(self.cfg_edit, 1)
        cfg_row.addWidget(cfg_button)
        self.speed = QSpinBox()
        self.speed.setRange(1, 60000)
        self.speed.setSuffix(" kHz")
        self.verify = QCheckBox(texts.OP_VERIFY)
        self.verify.setChecked(True)
        self.i2c_address = QComboBox()
        for address in range(0x50, 0x58):
            self.i2c_address.addItem(f"0x{address:02X}", address)
        self.i2c_power = QCheckBox(texts.OP_I2C_POWER)
        self.i2c_power.setChecked(True)
        self.host_reset = QCheckBox(texts.OP_HOST_RESET)
        self.jtagsel = QCheckBox(texts.OP_JTAGSEL)
        self.jtagsel.setToolTip(texts.OP_JTAGSEL_TIP)
        self.boot0 = QComboBox()
        for value, label in texts.OP_BOOT0_CHOICES:
            self.boot0.addItem(label, value)
        self.baud = QComboBox()
        for baud in TERMINAL_BAUDS:
            self.baud.addItem(f"{baud} bit/s", baud)
        self.entry = QCheckBox(texts.OP_UART_ENTRY)
        self.entry.setChecked(True)

        self.engine_box = QComboBox()
        self.engine_box.activated.connect(
            lambda _=0: self.engine_selected.emit(str(self.engine_box.currentData()))
        )

        self.form = QFormLayout()
        self.form.addRow(texts.OP_ENGINE, self.engine_box)
        self.form.addRow(texts.OP_FILE, file_row)
        self.form.addRow(texts.OP_ADDRESS, self.address_edit)
        self.form.addRow(texts.OP_TARGET_CFG, self.cfg_row)
        self.form.addRow(texts.OP_SPEED, self.speed)
        self.form.addRow(texts.OP_BAUD, self.baud)
        self.form.addRow("", self.entry)
        self.form.addRow("", self.verify)
        self.form.addRow(texts.OP_I2C_ADDRESS, self.i2c_address)
        self.form.addRow("", self.i2c_power)
        self.form.addRow("", self.host_reset)
        self.form.addRow(texts.OP_BOOT0, self.boot0)
        self.form.addRow("", self.jtagsel)
        self.form_box = QWidget()
        self.form_box.setLayout(self.form)

        self.button_grid = QGridLayout()
        self.reason = QLabel()
        self.reason.setWordWrap(True)
        self.reason.setStyleSheet("color: #e65100;")

        layout = QVBoxLayout(self)
        layout.addWidget(self.info)
        layout.addWidget(self.form_box)
        layout.addLayout(self.button_grid)
        layout.addWidget(self.reason)
        layout.addStretch(1)

        file_button.clicked.connect(self._choose_file)
        cfg_button.clicked.connect(self._choose_cfg)
        for widget in (self.file_edit, self.address_edit, self.cfg_edit):
            widget.textEdited.connect(lambda _=None: self.values_changed.emit())
        self.speed.valueChanged.connect(lambda _=None: self.values_changed.emit())
        for check in (self.verify, self.i2c_power, self.host_reset, self.jtagsel):
            check.toggled.connect(lambda _=None: self.values_changed.emit())
        self.i2c_address.currentIndexChanged.connect(lambda _=None: self.values_changed.emit())
        self.boot0.currentIndexChanged.connect(lambda _=None: self.values_changed.emit())
        self.set_target(None, None, "", "")

    # --- target -------------------------------------------------------------------

    def set_target(
        self, profile: Profile | None, family: Family | None, connector: str, engine: str
    ) -> None:
        self.profile, self.family, self.connector, self.engine = profile, family, connector, engine
        for button in self.buttons.values():
            self.button_grid.removeWidget(button)
            button.hide()
            button.setParent(None)
            button.deleteLater()
        self.buttons = {}
        supported = profile is not None and engine in ENGINES
        self.form_box.setVisible(supported)
        if profile is None:
            self.info.setText(texts.NO_TARGET)
            self._refresh()
            return
        if not supported:
            self.info.setText(texts.OP_ENGINE_LATER.format(engine=engine))
            self._refresh()
            return
        assert profile is not None
        self.engine_box.blockSignals(True)
        self.engine_box.clear()
        for name in profile.engines:
            self.engine_box.addItem(texts.ENGINE_NAMES.get(name, name), name)
        self.engine_box.setCurrentIndex(max(self.engine_box.findData(engine), 0))
        self.engine_box.blockSignals(False)
        self._set_row_visible(self.engine_box, len(profile.engines) > 1)
        params = family.params if family else {}
        memory = engine in MEMORY_ENGINES
        if memory:
            bus = "I2C" if engine == "i2c-builtin" else "SPI"
            self.info.setText(texts.OP_INFO_MEMORY.format(bus=bus, profile=profile.name))
            self.file_edit.setPlaceholderText(texts.OP_MEMORY_FILE_HINT)
        elif engine in UART_ENGINES:
            info = {"esptool": texts.OP_INFO_ESPTOOL, "updi": texts.OP_INFO_UPDI}.get(
                engine, texts.OP_INFO_UART
            )
            self.info.setText(info.format(profile=profile.name, line=profile.line))
            self.file_edit.setPlaceholderText(
                texts.OP_MSP430_FILE_HINT if engine == "msp430-bsl" else texts.OP_UART_FILE_HINT
            )
        else:
            tool = texts.ENGINE_NAMES.get(engine, engine)
            self.info.setText(texts.OP_INFO.format(tool=tool, profile=profile.name))
            self.file_edit.setPlaceholderText(texts.OP_FILE_HINT)
        openocd_engine = engine == "openocd"
        self._set_row_visible(self.address_edit, openocd_engine or engine == "esptool")
        needs_cfg = openocd_engine and not params.get("target_cfg")
        self._set_row_visible(self.cfg_row, needs_cfg)
        self._set_row_visible(self.verify, not openocd_engine)
        self._set_row_visible(self.i2c_address, engine == "i2c-builtin")
        self._set_row_visible(self.i2c_power, engine == "i2c-builtin")
        spi_engine = engine in ("spi-builtin", "flashrom")
        self._set_row_visible(
            self.host_reset,
            spi_engine and connector == "tc2050" and profile.host_reset,
        )
        self._set_row_visible(self.verify, not openocd_engine)
        if not (spi_engine and connector == "tc2050"):
            self.host_reset.setChecked(False)
        self._set_row_visible(self.boot0, self._boot0_available())
        uart_engine = engine in UART_ENGINES
        self._set_row_visible(self.speed, not uart_engine)
        self._set_row_visible(self.baud, uart_engine)
        self._set_row_visible(
            self.entry, uart_engine and connector == "tc2050" and bool(profile.entry)
        )
        if uart_engine:
            self.baud.setCurrentIndex(max(self.baud.findData(profile.baud), 0))
        self._set_row_visible(
            self.jtagsel,
            profile.aux == "jtagsel" and connector == "tc2050" and engine == "openfpgaloader",
        )
        base = params.get("flash_base")
        if openocd_engine and isinstance(base, int) and not self.address_edit.text():
            self.address_edit.setText(f"0x{base:08X}")
        if profile.speed_max:
            self.speed.setMaximum(profile.speed_max)
        if profile.speed_default:
            self.speed.setValue(profile.speed_default)
        for index, operation in enumerate(profile.operations):
            button = QPushButton(texts.OP_BUTTONS.get(operation, operation))
            button.clicked.connect(lambda _=False, op=operation: self.request(op))
            self.button_grid.addWidget(button, index // 4, index % 4)
            self.buttons[operation] = button
        self._refresh()

    def _boot0_available(self) -> bool:
        profile = self.profile
        return (
            profile is not None
            and profile.aux == "boot0"
            and self.connector == "tc2050"
            and self.engine == "openocd"
        )

    def boot0_value(self) -> int | None:
        if not self._boot0_available():
            return None
        value = self.boot0.currentData()
        return int(value) if isinstance(value, int) else None

    def _set_row_visible(self, field: QWidget, visible: bool) -> None:
        self.form.setRowVisible(field, visible)

    def set_device(self, ready: bool, busy: bool, lines: int | None) -> None:
        self._ready, self._busy, self._lines = ready, busy, lines
        self._refresh()

    def _refresh(self) -> None:
        reason = ""
        if self.profile is not None and self.engine in ENGINES:
            if not self._ready:
                reason = texts.OP_NOT_READY
            elif self._busy:
                reason = texts.OP_BUSY
            else:
                requirements = interlocks.requirements_for(self.profile.interface)
                reason = interlocks.blocking_reason(requirements, self._lines)
        params = self.family.params if self.family else {}
        for operation, button in self.buttons.items():
            unsupported = self.engine == "openocd" and not openocd.supports(operation, params)
            button.setEnabled(not reason and not unsupported)
            button.setToolTip(texts.OP_UNSUPPORTED if unsupported else reason)
        self.reason.setText(reason)

    # --- values (presets) -----------------------------------------------------------

    def values(self) -> dict[str, Any]:
        return {
            "file": self.file_edit.text().strip(),
            "address": self.address_edit.text().strip(),
            "target_cfg": self.cfg_edit.text().strip(),
            "speed_khz": self.speed.value(),
            "verify": self.verify.isChecked(),
            "i2c_address": self.i2c_address.currentData(),
            "allow_power": self.i2c_power.isChecked(),
            "host_reset": self.host_reset.isChecked(),
            "jtagsel": self.jtagsel.isChecked(),
            "boot0": "" if self.boot0.currentData() is None else self.boot0.currentData(),
            "baudrate": self.baud.currentData(),
            "entry": self.entry.isChecked(),
        }

    def apply_values(self, values: dict[str, Any]) -> None:
        self.file_edit.setText(str(values.get("file", "")))
        self.address_edit.setText(str(values.get("address", "")))
        self.cfg_edit.setText(str(values.get("target_cfg", "")))
        speed = values.get("speed_khz")
        if isinstance(speed, int):
            self.speed.setValue(speed)
        for key, check in (
            ("verify", self.verify),
            ("allow_power", self.i2c_power),
            ("host_reset", self.host_reset),
            ("jtagsel", self.jtagsel),
            ("entry", self.entry),
        ):
            value = values.get(key)
            if isinstance(value, bool):
                check.setChecked(value)
        boot0 = values.get("boot0", "")
        index = self.boot0.findData(boot0 if isinstance(boot0, int) else None)
        self.boot0.setCurrentIndex(max(index, 0))
        baud = values.get("baudrate")
        if isinstance(baud, int) and self.baud.findData(baud) >= 0:
            self.baud.setCurrentIndex(self.baud.findData(baud))
        address = values.get("i2c_address")
        if isinstance(address, int):
            index = self.i2c_address.findData(address)
            if index >= 0:
                self.i2c_address.setCurrentIndex(index)

    # --- running ------------------------------------------------------------------

    def _choose_file(self) -> None:
        name, _ = QFileDialog.getOpenFileName(
            self, texts.OP_FILE, self.file_edit.text(), texts.OP_FILE_FILTER
        )
        if name:
            self.file_edit.setText(name)
            self.values_changed.emit()

    def _choose_cfg(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, texts.OP_TARGET_CFG, "", "*.cfg")
        if name:
            self.cfg_edit.setText(name)
            self.values_changed.emit()

    def build_request(
        self, operation: str, output: Path | None = None
    ) -> operations.OperationRequest:
        assert self.profile is not None
        file_text = self.file_edit.text().strip()
        file = output if output is not None else (Path(file_text) if file_text else None)
        if (
            operation not in operations.FILE_OPERATIONS
            and operation not in operations.OUTPUT_OPERATIONS
        ):
            file = None
        cfg = self.cfg_edit.text().strip()
        return operations.OperationRequest(
            profile=self.profile,
            family=self.family,
            connector=self.connector,
            engine=self.engine,
            operation=operation,
            file=file,
            address=operations.parse_address(self.address_edit.text()),
            speed_khz=self.speed.value(),
            verify=self.verify.isChecked(),
            target_cfg=Path(cfg) if cfg else None,
            preset=self.preset_name,
            i2c_address=int(self.i2c_address.currentData()),
            allow_power=self.i2c_power.isChecked(),
            host_reset=self.host_reset.isChecked() and self.host_reset.isVisibleTo(self),
            boot0=self.boot0_value(),
            jtagsel=self.jtagsel.isChecked() and self.jtagsel.isVisibleTo(self),
            baudrate=int(self.baud.currentData()) if self.engine in UART_ENGINES else None,
            entry=self.entry.isChecked(),
        )

    def _warnings(self) -> list[str]:
        assert self.profile is not None
        result = []
        for warning in self.profile.warnings:
            prefix = warning.split(":", 1)[0].lower()
            if prefix in CONNECTORS and prefix != self.connector:
                continue
            result.append(warning)
        return result

    def confirm(self, operation: str) -> bool:
        """Session warning (WF-14, BL-8) and confirmation of destructive operations."""
        assert self.profile is not None
        key = (self.profile.id, self.connector)
        warnings = self._warnings()
        if warnings and key not in self._acknowledged:
            answer = QMessageBox.warning(
                self,
                texts.OP_WARNING_TITLE,
                "\n\n".join(warnings) + "\n\n" + texts.OP_WARNING_CONFIRM,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return False
            self._acknowledged.add(key)
        if operation in operations.DESTRUCTIVE:
            text = texts.OP_CONFIRM.get(operation, texts.OP_CONFIRM_DEFAULT)
            answer = QMessageBox.question(self, texts.OP_CONFIRM_TITLE, text)
            if answer != QMessageBox.StandardButton.Yes:
                return False
        return True

    def request(self, operation: str) -> None:
        output = None
        if operation in operations.OUTPUT_OPERATIONS and self.engine in FILE_DIALOG_ENGINES:
            name, _ = QFileDialog.getSaveFileName(self, texts.OP_READ_TO, "odczyt.bin", "*.bin")
            if not name:
                return
            output = Path(name)
        if not self.confirm(operation):
            return
        try:
            request = self.build_request(operation, output)
        except ProfileError as exc:
            QMessageBox.warning(self, texts.OP_ERROR_TITLE, exc.message)
            return
        self.run_requested.emit(request)
