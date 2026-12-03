"""Dialog "Pierwsze uruchomienie" (doc/app/interfejs.md, 5): steps of preparing a programmer.

Each step shows its state and opens the dialog that performs it; every step can be
skipped. The states are refreshed while the dialog is open, so a step done in another
dialog is marked at once.
"""

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from uniprog.gui import texts

REFRESH_MS = 1000

OK_STYLE = "color: #2e7d32;"
TODO_STYLE = "color: #ef6c00;"
INFO_STYLE = "color: palette(mid);"


@dataclass(frozen=True)
class Step:
    title: str
    description: str
    state: Callable[[], tuple[str, bool | None]]
    """Text and result: True done, False to do, None not applicable now."""
    action: Callable[[], object]
    button: str


class FirstRunDialog(QDialog):
    def __init__(
        self,
        steps: list[Step],
        show_on_start: bool,
        on_close: Callable[[bool], None],
        parent: QWidget | None = None,
    ) -> None:
        """``on_close(show_on_start)`` stores the choice of the check box."""
        super().__init__(parent)
        self.setWindowTitle(texts.FIRST_RUN_TITLE)
        self.resize(720, 420)
        self.steps = steps
        self._on_close = on_close
        intro = QLabel(texts.FIRST_RUN_INTRO)
        intro.setWordWrap(True)
        grid = QGridLayout()
        self.state_labels: list[QLabel] = []
        self.buttons: list[QPushButton] = []
        for row, step in enumerate(steps):
            title = QLabel(f"<b>{row + 1}. {step.title}</b><br>{step.description}")
            title.setWordWrap(True)
            state = QLabel()
            state.setWordWrap(True)
            button = QPushButton(step.button)
            button.clicked.connect(lambda _=False, s=step: s.action())
            grid.addWidget(title, row, 0)
            grid.addWidget(state, row, 1)
            grid.addWidget(button, row, 2)
            self.state_labels.append(state)
            self.buttons.append(button)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        self.show_on_start = QCheckBox(texts.FIRST_RUN_SHOW_ON_START)
        self.show_on_start.setChecked(show_on_start)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addLayout(grid)
        layout.addStretch(1)
        layout.addWidget(self.show_on_start)
        layout.addWidget(buttons)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(REFRESH_MS)
        self.finished.connect(self._closed)
        self.refresh()

    def refresh(self) -> list[bool | None]:
        results = []
        for label, step in zip(self.state_labels, self.steps, strict=True):
            text, done = step.state()
            mark = {True: "✓ ", False: "• ", None: ""}[done]
            style = {True: OK_STYLE, False: TODO_STYLE, None: INFO_STYLE}[done]
            label.setText(mark + text)
            label.setStyleSheet(style)
            results.append(done)
        return results

    def _closed(self, _result: int = 0) -> None:
        self.timer.stop()
        self._on_close(self.show_on_start.isChecked())
