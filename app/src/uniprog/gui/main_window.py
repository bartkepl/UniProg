"""Main window: device bar, target panel, tabs, presets (doc/app/interfejs.md 1)."""

import logging
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from uniprog import __version__
from uniprog.errors import ProfileError
from uniprog.gui import texts
from uniprog.gui.pages.connection import ConnectionPage
from uniprog.gui.widgets.target_panel import TargetPanel
from uniprog.storage import presets
from uniprog.storage import settings as settings_store
from uniprog.storage.settings import Settings
from uniprog.targets.model import Preset, Profile

log = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    def __init__(
        self,
        profiles: list[Profile],
        settings: Settings,
        settings_path: Path | None = None,
        simulated: bool = False,
        profile_errors: int = 0,
    ) -> None:
        super().__init__()
        self.simulated = simulated
        self.settings = settings
        self.settings_path = settings_path
        self.preset: Preset | None = None
        self.preset_modified = False
        self._loading_preset = False

        self.device_label = QLabel(texts.DEVICE_SIMULATED if simulated else texts.DEVICE_NONE)
        self.vref_label = QLabel(f"{texts.INDICATOR_VREF} ○ {texts.INDICATOR_UNKNOWN}")
        self.i2c_label = QLabel(f"{texts.INDICATOR_I2C_VCC} ○ {texts.INDICATOR_UNKNOWN}")
        self.mode_label = QLabel()
        device_bar = QWidget()
        bar = QHBoxLayout(device_bar)
        bar.setContentsMargins(6, 4, 6, 4)
        for widget in (self.device_label, self.vref_label, self.i2c_label, self.mode_label):
            bar.addWidget(widget)
            bar.addSpacing(18)
        bar.addStretch(1)

        self.target_panel = TargetPanel(profiles)
        self.connection_page = ConnectionPage()
        self.tabs = QTabWidget()
        self.tabs.addTab(self.connection_page, texts.TAB_CONNECTION)
        for title in (texts.TAB_OPERATIONS, texts.TAB_LOG):
            placeholder = QLabel(texts.TAB_PLACEHOLDER.format(tab=title))
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabs.addTab(placeholder, title)

        splitter = QSplitter()
        splitter.addWidget(self.target_panel)
        splitter.addWidget(self.tabs)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 840])

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(device_bar)
        layout.addWidget(splitter, 1)
        self.setCentralWidget(central)
        self.setMinimumSize(1100, 700)

        self._build_menus()
        self.target_panel.selection_changed.connect(self._on_selection_changed)
        if profile_errors:
            self.statusBar().showMessage(texts.PROFILES_FAILED.format(count=profile_errors))

        self._restore_state()
        self._update_title()

    # --- menus --------------------------------------------------------------------

    def _build_menus(self) -> None:
        menu_file = self.menuBar().addMenu(texts.MENU_FILE)
        self.action_new = QAction(texts.ACTION_NEW_PRESET, self)
        self.action_open = QAction(texts.ACTION_OPEN_PRESET, self)
        self.action_open.setShortcut(QKeySequence.StandardKey.Open)
        self.action_save = QAction(texts.ACTION_SAVE_PRESET, self)
        self.action_save.setShortcut(QKeySequence.StandardKey.Save)
        self.action_save_as = QAction(texts.ACTION_SAVE_PRESET_AS, self)
        self.recent_menu = QMenu(texts.MENU_RECENT, self)
        action_quit = QAction(texts.ACTION_QUIT, self)
        self.action_new.triggered.connect(self.new_preset)
        self.action_open.triggered.connect(self._ask_open_preset)
        self.action_save.triggered.connect(self._save_preset_interactive)
        self.action_save_as.triggered.connect(self._save_preset_as_interactive)
        action_quit.triggered.connect(self.close)
        menu_file.addActions(
            [self.action_new, self.action_open, self.action_save, self.action_save_as]
        )
        menu_file.addMenu(self.recent_menu)
        menu_file.addSeparator()
        menu_file.addAction(action_quit)
        self._fill_recent_menu()

        for title in (texts.MENU_PROGRAMMER, texts.MENU_TOOLS):
            menu = self.menuBar().addMenu(title)
            placeholder = menu.addAction(texts.NOT_IN_M1)
            placeholder.setEnabled(False)
        menu_help = self.menuBar().addMenu(texts.MENU_HELP)
        about = menu_help.addAction(texts.ACTION_ABOUT)
        about.triggered.connect(
            lambda: QMessageBox.about(
                self, texts.APP_NAME, texts.ABOUT_TEXT.format(version=__version__)
            )
        )

    def _fill_recent_menu(self) -> None:
        self.recent_menu.clear()
        if not self.settings.recent_presets:
            empty = self.recent_menu.addAction(texts.RECENT_EMPTY)
            empty.setEnabled(False)
            return
        for path_text in self.settings.recent_presets:
            action = self.recent_menu.addAction(path_text)
            action.triggered.connect(lambda _=False, p=path_text: self.open_preset(Path(p)))

    # --- selection ----------------------------------------------------------------

    def _on_selection_changed(self) -> None:
        profile = self.target_panel.profile()
        connector_id = self.target_panel.connector_id()
        self.connection_page.show_target(profile, connector_id)
        mode = texts.MODE_NAMES.get(profile.interface.value, "") if profile else ""
        self.mode_label.setText(texts.MODE_LABEL.format(mode=mode) if mode else "")
        if self.preset is not None and not self._loading_preset:
            self.preset_modified = True
        self._update_title()

    def _update_title(self) -> None:
        name = self.preset.name if self.preset else ""
        self.setWindowTitle(
            texts.window_title(__version__, self.simulated, name, self.preset_modified)
        )
        self.target_panel.set_preset_name(name, self.preset_modified)

    # --- presets ------------------------------------------------------------------

    def new_preset(self) -> None:
        self.preset = Preset(name=self._default_preset_name())
        self.preset_modified = True
        self._update_title()

    def _default_preset_name(self) -> str:
        profile = self.target_panel.profile()
        return profile.name if profile else "Nowy preset"

    def open_preset(self, path: Path) -> bool:
        try:
            preset = presets.load(path)
        except ProfileError as exc:
            log.warning("Preset not loaded: %s (%s)", exc.message, exc.details)
            QMessageBox.warning(self, texts.PRESET_LOAD_FAILED, f"{exc.message}\n{path}")
            self.settings.remove_recent(path)
            self._fill_recent_menu()
            return False
        self._loading_preset = True
        try:
            found = self.target_panel.select(preset.profile, preset.family, preset.connector)
        finally:
            self._loading_preset = False
        if not found:
            QMessageBox.warning(
                self,
                texts.PRESET_LOAD_FAILED,
                texts.PRESET_UNKNOWN_PROFILE.format(profile=preset.profile),
            )
            return False
        self.preset = preset
        self.preset_modified = False
        self.settings.add_recent(path)
        self._fill_recent_menu()
        self._update_title()
        return True

    def save_preset(self, path: Path | None = None) -> bool:
        if self.preset is None:
            self.preset = Preset(name=self._default_preset_name())
        target = path or self.preset.path
        if target is None:
            return False
        profile = self.target_panel.profile()
        if profile is not None:
            if self.preset.profile != profile.id or self.preset.engine not in profile.engines:
                self.preset.engine = profile.engines[0]
            self.preset.profile = profile.id
        self.preset.family = self.target_panel.family_id()
        self.preset.connector = self.target_panel.connector_id()
        presets.save(self.preset, target)
        self.preset_modified = False
        self.settings.add_recent(target)
        self._fill_recent_menu()
        self._update_title()
        return True

    def _ask_open_preset(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, texts.ACTION_OPEN_PRESET, "", texts.PRESET_FILTER
        )
        if path:
            self.open_preset(Path(path))

    def _save_preset_interactive(self) -> None:
        if self.preset is None or self.preset.path is None:
            self._save_preset_as_interactive()
        else:
            self.save_preset()

    def _save_preset_as_interactive(self) -> None:
        name = self.preset.name if self.preset else self._default_preset_name()
        name, ok = QInputDialog.getText(
            self, texts.ACTION_SAVE_PRESET_AS, texts.PRESET_NAME_PROMPT, text=name
        )
        if not ok:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, texts.ACTION_SAVE_PRESET_AS, "", texts.PRESET_FILTER
        )
        if not path:
            return
        if not path.endswith(presets.SUFFIX):
            path = path.removesuffix(".toml") + presets.SUFFIX
        if self.preset is None:
            self.preset = Preset()
        self.preset.name = name
        self.save_preset(Path(path))

    # --- window state (WF-73) -------------------------------------------------------

    def _restore_state(self) -> None:
        s = self.settings
        if s.geometry:
            self.restoreGeometry(QByteArray.fromBase64(s.geometry.encode("ascii")))
        else:
            self.resize(1100, 700)
        if s.last_profile:
            self.target_panel.select(s.last_profile, s.last_family, s.last_connector)

    def store_state(self) -> None:
        s = self.settings
        s.geometry = bytes(self.saveGeometry().toBase64().data()).decode("ascii")
        profile = self.target_panel.profile()
        s.last_profile = profile.id if profile else ""
        s.last_family = self.target_panel.family_id()
        s.last_connector = self.target_panel.connector_id()
        try:
            settings_store.save(s, self.settings_path)
        except OSError as exc:
            log.warning("Settings not saved: %s", exc)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.preset is not None and self.preset_modified:
            answer = QMessageBox.question(
                self,
                texts.APP_NAME,
                texts.PRESET_UNSAVED,
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return
            if answer == QMessageBox.StandardButton.Save:
                self._save_preset_interactive()
        self.store_state()
        event.accept()
