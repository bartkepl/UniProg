"""Dialog "Sterownik USB": WinUSB state, installation with wdi-simple, Zadig instructions
(WF-02, ADR 0011, ADR 0018).

The installation runs in a worker thread (it waits for the UAC prompt and for Windows);
the result comes back to the GUI thread through a Qt signal.
"""

import threading
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from uniprog.gui import texts
from uniprog.hw.board import DeviceInfo
from uniprog.tools import wdi


class _Bridge(QObject):
    finished = Signal(object)


class DriverDialog(QDialog):
    def __init__(
        self,
        device: DeviceInfo | None,
        installer: Callable[[], wdi.InstallResult] | None,
        on_result: Callable[[wdi.InstallResult], None],
        parent: QWidget | None = None,
    ) -> None:
        """``installer`` None: wdi-simple is not available (Zadig instructions only)."""
        super().__init__(parent)
        self.setWindowTitle(texts.DRIVER_TITLE)
        self.resize(640, 520)
        self._installer = installer
        self._on_result = on_result
        self.running = False
        self.install_result: wdi.InstallResult | None = None
        self._bridge = _Bridge()
        self._bridge.finished.connect(self._finished)

        if device is None:
            state = texts.DRIVER_STATE_NONE
        elif not device.configured:
            state = texts.UNCONFIGURED_HELP
        elif device.driver_ok:
            state = texts.DRIVER_STATE_OK.format(serial=device.serial)
        else:
            state = texts.DRIVER_STATE_MISSING
        self.state = QLabel(state)
        self.state.setWordWrap(True)

        self.install_button = QPushButton(
            texts.DRIVER_REINSTALL
            if device is not None and device.driver_ok
            else texts.DRIVER_INSTALL
        )
        self.install_button.clicked.connect(self.install)
        self.blocked = ""
        if installer is None:
            self.blocked = texts.DRIVER_NO_WDI
        elif device is not None and not device.configured:
            self.blocked = texts.DRIVER_UNCONFIGURED_BLOCK
        self.install_button.setEnabled(not self.blocked)
        self.status = QLabel(self.blocked or texts.DRIVER_INSTALL_INFO)
        self.status.setWordWrap(True)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setVisible(False)

        zadig = QGroupBox(texts.DRIVER_ZADIG_TITLE)
        zadig_text = QLabel(texts.DRIVER_HELP)
        zadig_text.setWordWrap(True)
        zadig_layout = QVBoxLayout(zadig)
        zadig_layout.addWidget(zadig_text)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(self.state)
        layout.addWidget(self.install_button)
        layout.addWidget(self.status)
        layout.addWidget(self.log, 1)
        layout.addWidget(zadig)
        layout.addWidget(buttons)

    def install(self) -> bool:
        if self._installer is None or self.running or self.blocked:
            return False
        self.running = True
        self.install_button.setEnabled(False)
        self.status.setText(texts.DRIVER_INSTALLING)
        installer = self._installer
        threading.Thread(
            target=lambda: self._bridge.finished.emit(installer()),
            name="wdi-simple",
            daemon=True,
        ).start()
        return True

    def _finished(self, result: wdi.InstallResult) -> None:
        self.running = False
        self.install_result = result
        self.install_button.setEnabled(True)
        self.status.setText(result.message)
        if result.log:
            self.log.setPlainText(result.log)
            self.log.setVisible(True)
        self._on_result(result)

    def reject(self) -> None:
        if not self.running:  # the installation cannot be interrupted
            super().reject()
