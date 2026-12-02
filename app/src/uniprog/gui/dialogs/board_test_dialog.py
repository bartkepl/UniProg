"""Dialog "Test płytki" (WF-06, TS-03): steps of ``core/board_test.py``.

Selecting a step writes its control state through ``DeviceService.apply_test_state``;
closing the dialog returns the programmer to the default state (``end_test``) and
saves the results.
"""

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from uniprog.core import board_test
from uniprog.core.board_test import Step, StepResult, Verdict
from uniprog.gui import texts

VERDICT_COLORS = {
    Verdict.OK: QColor("#2e7d32"),
    Verdict.FAIL: QColor("#c62828"),
    Verdict.SKIPPED: QColor("#757575"),
}


def parse_volts(text: str) -> float | None:
    """Accepts a decimal comma; empty text means "not measured"."""
    text = text.strip().replace(",", ".").removesuffix("V").strip()
    if not text:
        return None
    return float(text)


class BoardTestDialog(QDialog):
    def __init__(
        self,
        serial: str,
        apply_state: Callable[[int, int], None],
        parent: QWidget | None = None,
        save_report: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{texts.TEST_TITLE} — {serial}")
        self.resize(1000, 640)
        self.serial = serial
        self._apply_state = apply_state
        self.results: dict[str, StepResult] = {s.id: StepResult(s.id) for s in board_test.STEPS}
        self.lines: int | None = None
        self.step: Step | None = None
        self.fields: dict[str, tuple[QLineEdit, QLabel]] = {}

        self.step_list = QListWidget()
        for step in board_test.STEPS:
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, step.id)
            self.step_list.addItem(item)
        self._refresh_list()

        self.title = QLabel()
        self.title.setStyleSheet("font-weight: bold; font-size: 14px;")
        self.instruction = QLabel()
        self.instruction.setWordWrap(True)
        self.inputs_label = QLabel()
        # Rich text always: Qt's auto-detection treats a line without tags as plain text
        # and would show the &nbsp; separators literally when all inputs match.
        self.inputs_label.setTextFormat(Qt.TextFormat.RichText)
        self.inputs_label.setWordWrap(True)
        self.form_host = QWidget()
        self.form = QFormLayout(self.form_host)
        self.confirm_label = QLabel()
        self.confirm = QComboBox()
        self.confirm.addItems(list(texts.TEST_CONFIRM_CHOICES))
        self.note = QLineEdit()
        self.status = QLabel()
        self.status.setWordWrap(True)

        self.accept_button = QPushButton(texts.TEST_ACCEPT)
        self.skip_button = QPushButton(texts.TEST_SKIP)
        self.next_button = QPushButton(texts.TEST_NEXT)
        self.finish_button = QPushButton(texts.TEST_FINISH)
        self.report_button = QPushButton(texts.TEST_SAVE_REPORT)
        self.report_button.setVisible(save_report is not None)
        if save_report is not None:
            self.report_button.clicked.connect(save_report)
        self.accept_button.clicked.connect(self.accept_step)
        self.skip_button.clicked.connect(self.skip_step)
        self.next_button.clicked.connect(self.next_step)
        self.finish_button.clicked.connect(self.accept)

        detail = QWidget()
        right = QVBoxLayout(detail)
        intro = QLabel(texts.TEST_INTRO)
        intro.setWordWrap(True)
        intro.setStyleSheet("color: #616161;")
        right.addWidget(intro)
        right.addWidget(self.title)
        right.addWidget(self.instruction)
        right.addWidget(QLabel(texts.TEST_INPUTS))
        right.addWidget(self.inputs_label)
        right.addWidget(self.form_host)
        confirm_row = QHBoxLayout()
        confirm_row.addWidget(self.confirm_label, 1)
        confirm_row.addWidget(self.confirm)
        right.addLayout(confirm_row)
        note_row = QHBoxLayout()
        note_row.addWidget(QLabel(texts.TEST_NOTE))
        note_row.addWidget(self.note, 1)
        right.addLayout(note_row)
        right.addWidget(self.status)
        right.addStretch(1)
        buttons = QHBoxLayout()
        for button in (self.accept_button, self.skip_button, self.next_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        buttons.addWidget(self.report_button)
        buttons.addWidget(self.finish_button)
        right.addLayout(buttons)

        splitter = QSplitter()
        splitter.addWidget(self.step_list)
        splitter.addWidget(detail)
        splitter.setSizes([300, 700])
        layout = QVBoxLayout(self)
        layout.addWidget(splitter)

        self.step_list.currentRowChanged.connect(self._select_row)
        self.step_list.setCurrentRow(0)

    # --- steps ----------------------------------------------------------------------

    def _refresh_list(self) -> None:
        for row, step in enumerate(board_test.STEPS):
            item = self.step_list.item(row)
            verdict = board_test.evaluate(step, self.results[step.id])
            item.setText(f"{verdict.value:>9}  {step.id}  {step.title}")
            item.setForeground(VERDICT_COLORS.get(verdict, QColor("#000000")))
            item.setToolTip(step.group)

    def _select_row(self, row: int) -> None:
        if row < 0:
            return
        self.select(board_test.STEPS[row])

    def select(self, step: Step) -> None:
        self.step = step
        result = self.results[step.id]
        self.title.setText(f"{step.group} — {step.id}: {step.title}")
        self.instruction.setText(step.instruction)
        while self.form.rowCount():
            self.form.removeRow(0)
        self.fields = {}
        for measurement in step.measurements:
            edit = QLineEdit()
            value = result.measured.get(measurement.id)
            edit.setText("" if value is None else f"{value:.3f}")
            edit.setPlaceholderText("V")
            mark = QLabel(texts.TEST_EXPECTED.format(range=measurement.expected))
            row = QHBoxLayout()
            row.addWidget(edit)
            row.addWidget(mark, 1)
            holder = QWidget()
            holder.setLayout(row)
            self.form.addRow(measurement.label, holder)
            self.fields[measurement.id] = (edit, mark)
        self.confirm_label.setText(step.confirm)
        self.confirm_label.setVisible(bool(step.confirm))
        self.confirm.setVisible(bool(step.confirm))
        self.confirm.setCurrentIndex(
            0 if result.confirmed is None else (1 if result.confirmed else 2)
        )
        self.note.setText(result.note)
        self.status.setText("")
        self._update_inputs()
        self._apply_state(step.value, step.outputs)

    def _collect(self) -> bool:
        assert self.step is not None
        result = self.results[self.step.id]
        for measurement in self.step.measurements:
            edit, _ = self.fields[measurement.id]
            try:
                value = parse_volts(edit.text())
            except ValueError:
                self.status.setText(texts.TEST_BAD_NUMBER.format(text=edit.text()))
                return False
            if value is None:
                result.measured.pop(measurement.id, None)
            else:
                result.measured[measurement.id] = value
        index = self.confirm.currentIndex()
        result.confirmed = None if index == 0 else index == 1
        result.note = self.note.text().strip()
        return True

    def accept_step(self) -> None:
        if self.step is None or not self._collect():
            return
        result = self.results[self.step.id]
        result.skipped = False
        if self.lines is not None:
            result.inputs = {
                board_test.INPUT_NAMES[mask]: int(bool(self.lines & mask))
                for mask, _ in self.step.inputs
            }
        self._refresh_list()
        verdict = board_test.evaluate(self.step, result)
        self.status.setText(f"{self.step.id}: {verdict.value}")
        if verdict is not Verdict.PENDING:
            if self.step_list.currentRow() + 1 == self.step_list.count():
                self.status.setText(f"{self.step.id}: {verdict.value}. {texts.TEST_DONE}")
                self.report_button.setDefault(True)
            self.next_step()

    def skip_step(self) -> None:
        if self.step is None:
            return
        self._collect()
        self.results[self.step.id].skipped = True
        self._refresh_list()
        self.next_step()

    def next_step(self) -> None:
        row = self.step_list.currentRow()
        if row + 1 < self.step_list.count():
            self.step_list.setCurrentRow(row + 1)

    # --- device events --------------------------------------------------------------

    def set_lines(self, value: int) -> None:
        self.lines = value
        self._update_inputs()

    def _update_inputs(self) -> None:
        if self.step is None:
            return
        expected = dict(self.step.inputs)
        parts = []
        for mask, name in board_test.INPUT_NAMES.items():
            value = "?" if self.lines is None else str(int(bool(self.lines & mask)))
            if mask in expected:
                text = texts.TEST_INPUT_EXPECTED.format(
                    name=name, value=value, expected=expected[mask]
                )
                if value != str(expected[mask]):
                    text = texts.TEST_INPUT_MISMATCH.format(text=text)
                parts.append(text)
            else:
                parts.append(texts.TEST_INPUT_FREE.format(name=name, value=value))
        self.inputs_label.setText("&nbsp;&nbsp;&nbsp;&nbsp;".join(parts))

    def state_applied(self, value: int, outputs: int, ok: bool, message: str) -> None:
        if self.step is None or (value, outputs) != (self.step.value, self.step.outputs):
            return
        result = self.results[self.step.id]
        if self.step.expect_refused:
            result.refused = not ok
            self.status.setText(
                texts.TEST_REFUSED_EXPECTED
                if not ok
                else texts.TEST_APPLIED.format(value=value, outputs=outputs)
            )
            self._refresh_list()
        elif ok:
            self.status.setText(texts.TEST_APPLIED.format(value=value, outputs=outputs))
        else:
            self.status.setText(texts.TEST_REFUSED.format(message=message))

    def has_results(self) -> bool:
        return any(
            board_test.evaluate(step, self.results[step.id]) is not Verdict.PENDING
            for step in board_test.STEPS
        )

    def report(self) -> str:
        return board_test.report_text(self.serial, self.results)
