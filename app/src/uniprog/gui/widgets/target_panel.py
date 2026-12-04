"""Target panel: preset name, profile tree, family and connector choice (interfejs.md 1)."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFormLayout,
    QLabel,
    QRadioButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from uniprog.gui import texts
from uniprog.targets.connectors import CONNECTORS
from uniprog.targets.model import Profile

PROFILE_ROLE = Qt.ItemDataRole.UserRole
CATEGORY_ORDER = {"ARM": 0, "MCU (UART)": 1, "FPGA": 2, "Pamięci": 3}


class TargetPanel(QWidget):
    """Emits ``selection_changed`` after every user or programmatic change of the selection."""

    selection_changed = Signal()

    def __init__(self, profiles: list[Profile], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._profiles = {p.id: p for p in profiles}
        self._updating = False

        self.preset_label = QLabel(texts.PRESET_NONE)
        self.preset_label.setWordWrap(True)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(True)
        self.family_combo = QComboBox()
        self.connector_box = QWidget()
        self.connector_layout = QVBoxLayout(self.connector_box)
        self.connector_layout.setContentsMargins(0, 0, 0, 0)
        self.connector_group = QButtonGroup(self)
        self.connector_group.setExclusive(True)
        self._connector_buttons: dict[str, QRadioButton] = {}

        form = QFormLayout()
        form.addRow(texts.FAMILY_LABEL, self.family_combo)
        form.addRow(texts.CONNECTOR_LABEL, self.connector_box)

        layout = QVBoxLayout(self)
        layout.addWidget(self.preset_label)
        layout.addWidget(self.tree, 1)
        layout.addLayout(form)

        self._fill_tree(profiles)
        self.tree.currentItemChanged.connect(self._on_profile_changed)
        self.family_combo.currentIndexChanged.connect(self._on_detail_changed)
        self.connector_group.buttonToggled.connect(self._on_connector_toggled)

    # --- content ------------------------------------------------------------------

    def _fill_tree(self, profiles: list[Profile]) -> None:
        categories: dict[str, QTreeWidgetItem] = {}
        for profile in sorted(
            profiles, key=lambda p: (CATEGORY_ORDER.get(p.category, 99), p.order, p.name)
        ):
            parent = categories.get(profile.category)
            if parent is None:
                parent = QTreeWidgetItem([profile.category])
                parent.setFlags(parent.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                self.tree.addTopLevelItem(parent)
                categories[profile.category] = parent
            item = QTreeWidgetItem([profile.name])
            item.setData(0, PROFILE_ROLE, profile.id)
            parent.addChild(item)
        self.tree.expandAll()

    def _item_for(self, profile_id: str) -> QTreeWidgetItem | None:
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            if top is None:
                continue
            for j in range(top.childCount()):
                child = top.child(j)
                if child is not None and child.data(0, PROFILE_ROLE) == profile_id:
                    return child
        return None

    def _rebuild_details(self, profile: Profile | None) -> None:
        self.family_combo.clear()
        for button in self._connector_buttons.values():
            self.connector_group.removeButton(button)
            self.connector_layout.removeWidget(button)
            button.hide()
            button.setParent(None)
            button.deleteLater()
        self._connector_buttons = {}
        if profile is None:
            self.family_combo.setEnabled(False)
            return
        if profile.families:
            for family in profile.families:
                self.family_combo.addItem(family.name, family.id)
            self.family_combo.setEnabled(True)
        else:
            self.family_combo.addItem(texts.FAMILY_NONE, "")
            self.family_combo.setEnabled(False)
        for connector_id in profile.connectors:
            button = QRadioButton(CONNECTORS[connector_id].title)
            self.connector_group.addButton(button)
            self.connector_layout.addWidget(button)
            self._connector_buttons[connector_id] = button
        next(iter(self._connector_buttons.values())).setChecked(True)

    # --- selection API --------------------------------------------------------------

    def profile(self) -> Profile | None:
        item = self.tree.currentItem()
        profile_id = item.data(0, PROFILE_ROLE) if item is not None else None
        return self._profiles.get(profile_id) if profile_id else None

    def family_id(self) -> str:
        value = self.family_combo.currentData()
        return value if isinstance(value, str) else ""

    def connector_id(self) -> str:
        for connector_id, button in self._connector_buttons.items():
            if button.isChecked():
                return connector_id
        return ""

    def select(self, profile_id: str, family_id: str = "", connector_id: str = "") -> bool:
        """Select a profile with optional family and connector; False if the profile is unknown."""
        item = self._item_for(profile_id)
        if item is None:
            return False
        self._updating = True
        try:
            if self.tree.currentItem() is not item:
                self.tree.setCurrentItem(item)
                self._rebuild_details(self._profiles[profile_id])
            if family_id:
                index = self.family_combo.findData(family_id)
                if index >= 0:
                    self.family_combo.setCurrentIndex(index)
            if connector_id in self._connector_buttons:
                self._connector_buttons[connector_id].setChecked(True)
        finally:
            self._updating = False
        self.selection_changed.emit()
        return True

    def set_preset_name(self, name: str, modified: bool) -> None:
        if not name:
            self.preset_label.setText(texts.PRESET_NONE)
        else:
            self.preset_label.setText(
                texts.PRESET_LABEL.format(name=name + (" *" if modified else ""))
            )

    # --- slots --------------------------------------------------------------------

    def _on_profile_changed(self, current: QTreeWidgetItem | None, _previous: object) -> None:
        if self._updating:
            return
        profile_id = current.data(0, PROFILE_ROLE) if current is not None else None
        self._updating = True
        try:
            self._rebuild_details(self._profiles.get(profile_id) if profile_id else None)
        finally:
            self._updating = False
        self.selection_changed.emit()

    def _on_detail_changed(self, _index: int) -> None:
        if not self._updating:
            self.selection_changed.emit()

    def _on_connector_toggled(self, _button: QRadioButton, checked: bool) -> None:
        if checked and not self._updating:
            self.selection_changed.emit()
