"""Dialog "Tryb seryjny" (WF-80, doc/app/interfejs.md): sequence, state, counters, log.

The runner (``core/serial.py``) belongs to the main window; the dialog chooses the
operations, starts and stops the mode and shows the runner state.
"""

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from uniprog.core.serial import Phase, SerialRunner
from uniprog.gui import texts

PHASE_STYLE = {
    Phase.STOPPED: "background: palette(window);",
    Phase.WAIT_TARGET: "background: #e3f2fd; color: #0d47a1;",
    Phase.RUNNING: "background: #fff8e1; color: #e65100;",
}
RESULT_STYLE = {True: "background: #e8f5e9; color: #1b5e20;", False: "background: #ffebee;"}


class SerialDialog(QDialog):
    def __init__(
        self,
        operations: list[tuple[str, str]],
        from_preset: bool,
        start: Callable[[list[str]], bool],
        stop: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        """``operations``: (operation id, title); with ``from_preset`` the list is the
        preset sequence and cannot be changed. ``start(ids)`` returns False when the
        mode cannot start (message shown by the caller)."""
        super().__init__(parent)
        self.setWindowTitle(texts.SERIAL_TITLE)
        self.resize(640, 560)
        self._start = start
        self._stop = stop
        self.running = False

        intro = QLabel(texts.SERIAL_INTRO_PRESET if from_preset else texts.SERIAL_INTRO)
        intro.setWordWrap(True)
        self.operations = QListWidget()
        for operation, title in operations:
            item = QListWidgetItem(title)
            item.setData(Qt.ItemDataRole.UserRole, operation)
            if not from_preset:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked)
            self.operations.addItem(item)
        self.operations.setMaximumHeight(140)
        self.from_preset = from_preset

        self.state = QLabel(texts.SERIAL_PHASE[Phase.STOPPED.value])
        self.state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = self.state.font()
        font.setPointSize(font.pointSize() + 8)
        font.setBold(True)
        self.state.setFont(font)
        self.state.setMinimumHeight(90)
        self.state.setWordWrap(True)
        self.counters = QLabel(texts.SERIAL_COUNTERS.format(ok=0, failed=0, total=0))
        self.history = QListWidget()
        self.start_button = QPushButton(texts.SERIAL_START)
        self.start_button.clicked.connect(self.toggle)
        close = QPushButton(texts.CLOSE)
        close.clicked.connect(self.close)

        buttons = QHBoxLayout()
        buttons.addWidget(self.counters, 1)
        buttons.addWidget(self.start_button)
        buttons.addWidget(close)
        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addWidget(self.operations)
        layout.addWidget(self.state)
        layout.addWidget(self.history, 1)
        layout.addLayout(buttons)

    def selected(self) -> list[str]:
        ids = []
        for row in range(self.operations.count()):
            item = self.operations.item(row)
            if self.from_preset or item.checkState() == Qt.CheckState.Checked:
                ids.append(str(item.data(Qt.ItemDataRole.UserRole)))
        return ids

    def select(self, ids: list[str]) -> None:
        for row in range(self.operations.count()):
            item = self.operations.item(row)
            checked = item.data(Qt.ItemDataRole.UserRole) in ids
            item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)

    def toggle(self) -> None:
        if self.running:
            self._stop()
            return
        self._start(self.selected())

    def update_state(self, runner: SerialRunner) -> None:
        self.running = runner.phase is not Phase.STOPPED
        self.operations.setEnabled(not self.running)
        self.start_button.setText(texts.SERIAL_STOP if self.running else texts.SERIAL_START)
        self.start_button.setEnabled(not runner.stopping)
        if runner.phase is Phase.RUNNING:
            step = runner.steps[runner.index]
            text = texts.SERIAL_RUNNING.format(
                n=runner.index + 1, total=len(runner.steps), title=step.title
            )
            style = PHASE_STYLE[Phase.RUNNING]
        elif runner.phase is Phase.WAIT_REMOVAL and runner.stats.results:
            last = runner.stats.results[-1]
            key = "ok" if last.ok else "failed"
            text = texts.SERIAL_RESULT[key].format(number=last.number, message=last.message)
            style = RESULT_STYLE[last.ok]
        else:
            text = texts.SERIAL_PHASE[runner.phase.value]
            style = PHASE_STYLE.get(runner.phase, "")
        if runner.stopping:
            text += "\n" + texts.SERIAL_STOPPING
        self.state.setText(text)
        self.state.setStyleSheet(style)
        stats = runner.stats
        self.counters.setText(
            texts.SERIAL_COUNTERS.format(ok=stats.ok, failed=stats.failed, total=stats.total)
        )
        if self.history.count() < len(stats.results):
            for result in stats.results[self.history.count() :]:
                verdict = "OK" if result.ok else texts.SERIAL_ERROR
                line = f"#{result.number}  {verdict}  {result.duration_s:.1f} s  {result.message}"
                self.history.insertItem(0, line.rstrip())

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.running:
            self._stop()
        super().closeEvent(event)
