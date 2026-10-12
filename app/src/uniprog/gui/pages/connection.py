"""Tab "Podłączenie": cable, connector drawings, pin table, board requirements (WF-12, WF-14)."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QGridLayout,
    QHeaderView,
    QLabel,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from uniprog.gui import texts
from uniprog.gui.widgets.connector_view import ROLE_COLORS, ConnectorView, text_color_for
from uniprog.targets.connectors import CONNECTORS, signals
from uniprog.targets.model import Profile


class ConnectionPage(QScrollArea):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        body = QWidget()
        self.setWidget(body)
        layout = QVBoxLayout(body)

        self.empty_label = QLabel(texts.NO_TARGET)
        self.cable_label = QLabel()
        self.cable_label.setWordWrap(True)
        self.warnings_label = QLabel()
        self.warnings_label.setWordWrap(True)
        self.warnings_label.setStyleSheet("color: #e65100; font-weight: bold;")
        self.drawings_label = QLabel(texts.STEP_DRAWINGS)

        drawings = QGridLayout()
        self.header_caption = QLabel()
        self.footprint_caption = QLabel()
        for caption in (self.header_caption, self.footprint_caption):
            caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.header_view = ConnectorView()
        self.footprint_view = ConnectorView()
        drawings.addWidget(self.header_caption, 0, 0)
        drawings.addWidget(self.footprint_caption, 0, 1)
        drawings.addWidget(self.header_view, 1, 0)
        drawings.addWidget(self.footprint_view, 1, 1)

        self.table = QTableWidget(0, len(texts.TABLE_HEADERS))
        self.table.setHorizontalHeaderLabels(list(texts.TABLE_HEADERS))
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)

        self.requirements_label = QLabel(texts.STEP_REQUIREMENTS)
        self.requirements_box = QVBoxLayout()
        self.manual_label = QLabel(texts.STEP_MANUAL)
        self._checks: list[QCheckBox] = []
        self._checked: set[tuple[str, str]] = set()
        """Ticked requirements per (profile, note); remembered for the session."""
        self._profile_id = ""

        layout.addWidget(self.empty_label)
        layout.addWidget(self.cable_label)
        layout.addWidget(self.warnings_label)
        layout.addWidget(self.drawings_label)
        layout.addLayout(drawings)
        layout.addWidget(self.table)
        layout.addWidget(self.requirements_label)
        layout.addLayout(self.requirements_box)
        layout.addWidget(self.manual_label)
        layout.addStretch(1)
        self._content = [
            self.cable_label,
            self.warnings_label,
            self.drawings_label,
            self.header_caption,
            self.footprint_caption,
            self.header_view,
            self.footprint_view,
            self.table,
            self.requirements_label,
            self.manual_label,
        ]
        self.show_target(None, "")

    def show_target(self, profile: Profile | None, connector_id: str) -> None:
        visible = profile is not None and connector_id in CONNECTORS
        self.empty_label.setVisible(not visible)
        for widget in self._content:
            widget.setVisible(visible)
        self._clear_requirements()
        if not visible:
            self.header_view.clear()
            self.footprint_view.clear()
            self.table.setRowCount(0)
            return
        assert profile is not None
        connector = CONNECTORS[connector_id]
        pin_signals = signals(connector_id, profile.interface, profile.labels_for(connector_id))
        self._profile_id = profile.id

        cable_text = texts.STEP_CABLE.format(
            cable=connector.cable, ref=connector.ref, title=connector.title
        )
        if connector.header.key:
            cable_text += texts.STEP_CABLE_KEY
        self.cable_label.setText(cable_text)

        warnings = [w for w in profile.warnings if self._applies(w, connector_id)]
        self.warnings_label.setText("<br>".join(texts.WARNING_PREFIX + w for w in warnings))
        self.warnings_label.setVisible(bool(warnings))

        self.header_caption.setText(texts.HEADER_CAPTION.format(ref=connector.ref))
        if connector.footprint.pin1_mark:
            self.footprint_caption.setText(texts.FOOTPRINT_CAPTION_SOIC)
        else:
            self.footprint_caption.setText(
                texts.FOOTPRINT_CAPTION_TAG.format(title=connector.title)
            )
        self.header_view.set_content(connector, connector.header, pin_signals)
        self.footprint_view.set_content(connector, connector.footprint, pin_signals)

        self.table.setRowCount(len(connector.nets))
        for row, pin in enumerate(connector.pin_numbers):
            signal = pin_signals[pin]
            role_item = QTableWidgetItem(texts.ROLE_NAMES[signal.role.value])
            color = ROLE_COLORS[signal.role]
            role_item.setBackground(color)
            role_item.setForeground(text_color_for(color))
            for column, item in enumerate(
                (
                    QTableWidgetItem(str(pin)),
                    QTableWidgetItem(signal.name),
                    QTableWidgetItem(connector.nets[pin]),
                    role_item,
                )
            ):
                self.table.setItem(row, column, item)
        self.table.setFixedHeight(
            self.table.horizontalHeader().height()
            + sum(self.table.rowHeight(r) for r in range(self.table.rowCount()))
            + 4
        )

        notes = [n for n in profile.notes if self._applies(n, connector_id)]
        if not notes:
            self.requirements_box.addWidget(self._make_check(texts.REQUIREMENTS_NONE, False))
        for note in notes:
            self.requirements_box.addWidget(self._make_check(note, True))

    @staticmethod
    def _applies(text: str, connector_id: str) -> bool:
        """A note or warning starting with "TC2030:" etc. applies only to that connector."""
        for other in CONNECTORS.values():
            if text.upper().startswith(other.id.upper() + ":"):
                return other.id == connector_id
        return True

    def _make_check(self, text: str, enabled: bool) -> QCheckBox:
        check = QCheckBox(text)
        check.setEnabled(enabled)
        key = (self._profile_id, text)
        check.setChecked(key in self._checked)
        check.toggled.connect(lambda on, k=key: self._remember(k, on))
        self._checks.append(check)
        return check

    def _remember(self, key: tuple[str, str], on: bool) -> None:
        if on:
            self._checked.add(key)
        else:
            self._checked.discard(key)

    def _clear_requirements(self) -> None:
        for check in self._checks:
            self.requirements_box.removeWidget(check)
            check.hide()
            check.setParent(None)
            check.deleteLater()
        self._checks = []
