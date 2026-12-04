"""Dialog "Most RFC 2217" (ADR 0016, step U-4): the programmer UART as a network serial
port on 127.0.0.1 for external programs (esptool, terminals).

The session belongs to ``DeviceService``; the dialog sends requests through callbacks and
shows ``BridgeState`` events. Closing the dialog stops the bridge (default state, WN-04).
"""

from collections.abc import Callable

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from uniprog.core.uart import DEFAULT_BAUD, TERMINAL_BAUDS
from uniprog.gui import texts
from uniprog.tools import esptool

DEFAULT_PORT = 2217
"""IANA port of RFC 2217 (telnet com-port control)."""


class BridgeDialog(QDialog):
    def __init__(
        self,
        serial: str,
        start: Callable[[int, int, bool], None],
        stop: Callable[[], None],
        warning: str = "",
        parent: QWidget | None = None,
        software: bool = False,
        software_forced: bool = False,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{texts.BRIDGE_TITLE} — {serial}")
        self._start, self._stop = start, stop
        self.is_open = False
        self.port = QSpinBox()
        self.port.setRange(1024, 65535)
        self.port.setValue(DEFAULT_PORT)
        self.baud = QComboBox()
        for baud in TERMINAL_BAUDS:
            self.baud.addItem(f"{baud} bit/s", baud)
        self.baud.setCurrentIndex(self.baud.findData(DEFAULT_BAUD))
        self.software = QCheckBox(texts.UART_SOFTWARE)
        self.software.setChecked(software or software_forced)
        self.software.setEnabled(not software_forced)
        self.button = QPushButton(texts.BRIDGE_START)
        self.button.clicked.connect(self.toggle)
        self.url = QLineEdit()
        self.url.setReadOnly(True)
        self.status = QLabel(texts.BRIDGE_STOPPED)
        self.status.setWordWrap(True)
        info = QLabel(texts.BRIDGE_INFO)
        info.setWordWrap(True)

        form = QFormLayout()
        form.addRow(texts.BRIDGE_PORT, self.port)
        form.addRow(texts.UART_BAUD, self.baud)
        form.addRow("", self.software)
        form.addRow(texts.BRIDGE_URL, self.url)
        layout = QVBoxLayout(self)
        layout.addWidget(info)
        if warning:
            note = QLabel(warning)
            note.setWordWrap(True)
            layout.addWidget(note)
        layout.addLayout(form)
        layout.addWidget(self.button)
        layout.addWidget(self.status)

    def toggle(self) -> None:
        if self.is_open:
            self._stop()
        else:
            self.button.setEnabled(False)
            self._start(self.port.value(), int(self.baud.currentData()), self.software.isChecked())

    def bridge_state(self, open_: bool, port: int, message: str) -> None:
        self.is_open = open_
        self.button.setEnabled(True)
        self.button.setText(texts.BRIDGE_STOP if open_ else texts.BRIDGE_START)
        for widget in (self.port, self.baud):
            widget.setEnabled(not open_)
        self.url.setText(esptool.port_url(port) if open_ else "")
        if open_:
            self.status.setText(texts.BRIDGE_RUNNING.format(url=esptool.port_url(port)))
        else:
            self.status.setText(message or texts.BRIDGE_STOPPED)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.is_open:
            self._stop()
        super().closeEvent(event)
