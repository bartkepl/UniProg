"""Dialog "Wariant płytki" (ADR 0016): setting per serial number and R59 detection."""

from collections.abc import Callable

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from uniprog.gui import texts
from uniprog.hw import variant
from uniprog.hw.variant import Detection, Variant


class VariantDialog(QDialog):
    def __init__(
        self,
        serial: str,
        setting: Variant,
        detected: Detection | None,
        detected_at: str,
        request_detect: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{texts.VARIANT_TITLE} — {serial}")
        self.serial = serial
        self.detected = detected
        self.detected_at = detected_at
        intro = QLabel(texts.VARIANT_INTRO)
        intro.setWordWrap(True)
        self.choice = QComboBox()
        for value, label in texts.VARIANT_CHOICES:
            self.choice.addItem(label, value)
        self.choice.setCurrentIndex(self.choice.findData(setting.value))
        self.detected_label = QLabel()
        self.in_force = QLabel()
        self.detect_button = QPushButton(texts.VARIANT_DETECT)
        self.detect_button.clicked.connect(request_detect)
        self.choice.currentIndexChanged.connect(lambda _=0: self._refresh())
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addWidget(self.choice)
        row = QHBoxLayout()
        row.addWidget(self.detected_label, 1)
        row.addWidget(self.detect_button)
        layout.addLayout(row)
        layout.addWidget(self.in_force)
        layout.addWidget(buttons)
        self._refresh()

    @property
    def setting(self) -> Variant:
        return Variant(self.choice.currentData())

    def set_detection(self, detection: Detection, when: str) -> None:
        if detection is not Detection.NOT_POSSIBLE:
            self.detected, self.detected_at = detection, when
        self._refresh(last=detection)

    def _refresh(self, last: Detection | None = None) -> None:
        if self.detected is None:
            text = texts.VARIANT_NEVER
        else:
            text = texts.VARIANT_DETECTED.format(
                result=texts.VARIANT_RESULTS[self.detected.value], when=self.detected_at
            )
        if last is Detection.NOT_POSSIBLE:
            text += " — " + texts.VARIANT_RESULTS[last.value]
        self.detected_label.setText(text)
        effective = variant.effective(self.setting, self.detected)
        self.in_force.setText(
            texts.VARIANT_IN_FORCE.format(
                variant=texts.VARIANT_NAMES[effective.value if effective else None]
            )
        )
