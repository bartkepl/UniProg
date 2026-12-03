"""Dialog "Terminal UART" (ADR 0016, step U-1): diagnostic terminal and loopback test.

The session belongs to ``DeviceService``; the dialog only sends requests through the
callbacks and shows ``UartState``, ``UartData`` and ``UartLoopback`` events. Closing the
dialog closes the session (default state, WN-04).
"""

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtGui import QCloseEvent, QFontDatabase, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from uniprog.core import uart
from uniprog.core.uart import LoopbackResult
from uniprog.gui import texts
from uniprog.hw.uart import soft

MAX_LOG_CHARS = 200_000


@dataclass
class UartActions:
    open: Callable[[int, bool], None]
    """(baud rate, software transport)"""
    close: Callable[[], None]
    write: Callable[[bytes], None]
    set_baudrate: Callable[[int], None]
    loopback: Callable[[], None]


class UartDialog(QDialog):
    def __init__(
        self,
        serial: str,
        actions: UartActions,
        warning: str = "",
        parent: QWidget | None = None,
        software: bool = False,
        software_forced: bool = False,
    ) -> None:
        """``software``: initial transport choice; ``software_forced``: board without R59,
        the hardware transport does not receive (ADR 0016)."""
        super().__init__(parent)
        self.setWindowTitle(f"{texts.UART_TITLE} — {serial}")
        self.resize(820, 600)
        self.uart_actions = actions
        self.is_open = False
        self.received = bytearray()
        self.loopback_results: tuple[LoopbackResult, ...] = ()

        intro = QLabel(texts.UART_INTRO)
        intro.setWordWrap(True)
        self.warning = QLabel(warning)
        self.warning.setWordWrap(True)
        self.warning.setStyleSheet("color: #c62828;")
        self.warning.setVisible(bool(warning))

        self.baud = QComboBox()
        self.baud.setEditable(True)
        for value in uart.TERMINAL_BAUDS:
            self.baud.addItem(str(value))
        self.baud.setCurrentText(str(uart.DEFAULT_BAUD))
        self.baud.activated.connect(lambda _=0: self._baud_changed())
        self.open_button = QPushButton(texts.UART_OPEN)
        self.open_button.clicked.connect(self._toggle)
        self.loopback_button = QPushButton(texts.UART_LOOPBACK)
        self.loopback_button.clicked.connect(self._loopback)
        self.software = QCheckBox(texts.UART_SOFTWARE)
        self.software.setToolTip(texts.UART_SOFTWARE_TIP.format(max=soft.MAX_BAUD))
        self.software.setChecked(software or software_forced)
        self.software_forced = software_forced
        self.hex = QCheckBox(texts.UART_HEX)
        self.hex.toggled.connect(lambda _=False: self._render())
        clear = QPushButton(texts.UART_CLEAR)
        clear.clicked.connect(self._clear)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.input = QLineEdit()
        self.input.returnPressed.connect(self.send)
        self.ending = QComboBox()
        for ending, label in texts.UART_ENDINGS:
            self.ending.addItem(label, ending)
        self.ending.setCurrentIndex(2)
        self.send_button = QPushButton(texts.UART_SEND)
        self.send_button.clicked.connect(self.send)
        self.status = QLabel()
        self.status.setWordWrap(True)

        top = QHBoxLayout()
        top.addWidget(QLabel(texts.UART_BAUD))
        top.addWidget(self.baud)
        top.addWidget(self.open_button)
        top.addWidget(self.loopback_button)
        top.addWidget(self.software)
        top.addStretch(1)
        top.addWidget(self.hex)
        top.addWidget(clear)
        bottom = QHBoxLayout()
        bottom.addWidget(self.input, 1)
        bottom.addWidget(self.ending)
        bottom.addWidget(self.send_button)
        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addWidget(self.warning)
        layout.addLayout(top)
        layout.addWidget(self.output, 1)
        layout.addLayout(bottom)
        layout.addWidget(self.status)
        self._update_buttons()

    # --- requests -----------------------------------------------------------------

    def _baud_value(self) -> int | None:
        try:
            value = int(self.baud.currentText().strip())
        except ValueError:
            return None
        return value if value > 0 else None

    def _toggle(self) -> None:
        if self.is_open:
            self.uart_actions.close()
            return
        baud = self._baud_value()
        if baud is not None:
            self.uart_actions.open(baud, self.software.isChecked())

    def _baud_changed(self) -> None:
        baud = self._baud_value()
        if self.is_open and baud is not None:
            self.uart_actions.set_baudrate(baud)

    def send(self) -> None:
        if not self.is_open:
            return
        text = self.input.text() + str(self.ending.currentData())
        if text:
            self.uart_actions.write(text.encode("utf-8"))
        self.input.clear()

    def _loopback(self) -> None:
        if self.is_open:
            self.status.setText(texts.UART_LOOPBACK_RUNNING)
            self.loopback_button.setEnabled(False)
            self.uart_actions.loopback()

    def _clear(self) -> None:
        self.received.clear()
        self._render()

    # --- events ---------------------------------------------------------------------

    def uart_state(
        self, is_open: bool, baudrate: int, message: str, software: bool = False
    ) -> None:
        self.is_open = is_open
        if message:
            self.status.setText(texts.UART_REFUSED.format(message=message))
        elif is_open:
            self.status.setText(
                texts.UART_OPENED.format(baud=baudrate, transport=texts.UART_TRANSPORT[software])
            )
        else:
            self.status.setText(texts.UART_CLOSED)
        self._update_buttons()

    def uart_data(self, data: bytes) -> None:
        self.received += data
        if len(self.received) > MAX_LOG_CHARS:
            del self.received[: len(self.received) - MAX_LOG_CHARS]
        self._render()

    def loopback_done(self, results: tuple[LoopbackResult, ...]) -> None:
        self.loopback_results = results
        self.loopback_button.setEnabled(self.is_open)
        ok = sum(1 for r in results if r.ok)
        self.status.setText(
            texts.UART_LOOPBACK_DONE.format(ok=ok, total=len(results))
            + "\n"
            + uart.summary(results)
        )

    def _render(self) -> None:
        if self.hex.isChecked():
            text = " ".join(f"{b:02X}" for b in self.received)
        else:
            text = self.received.decode("utf-8", errors="replace")
        self.output.setPlainText(text)
        self.output.moveCursor(QTextCursor.MoveOperation.End)

    def _update_buttons(self) -> None:
        self.open_button.setText(texts.UART_CLOSE if self.is_open else texts.UART_OPEN)
        for widget in (self.loopback_button, self.send_button, self.input):
            widget.setEnabled(self.is_open)
        self.software.setEnabled(not self.is_open and not self.software_forced)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.is_open:
            self.uart_actions.close()
        super().closeEvent(event)

    def done(self, result: int) -> None:
        if self.is_open:
            self.uart_actions.close()
        super().done(result)
