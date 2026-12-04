"""Main window: device bar, target panel, tabs, presets (doc/app/interfejs.md 1)."""

import dataclasses
import functools
import logging
import os
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QFont, QFontMetrics, QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from uniprog import __version__
from uniprog.core import board_test, diagnostics, operations, serial, uart
from uniprog.core.device import DeviceService
from uniprog.core.events import (
    BoardTestState,
    BridgeState,
    DeviceState,
    EepromRead,
    EepromWritten,
    Event,
    JobFinished,
    JobProgress,
    JobStarted,
    LinesChanged,
    LogLine,
    StateChanged,
    UartData,
    UartLoopback,
    UartState,
    VariantDetected,
)
from uniprog.errors import ProfileError
from uniprog.gui import texts
from uniprog.gui.bridge import EventBridge
from uniprog.gui.dialogs.about_dialog import AboutDialog
from uniprog.gui.dialogs.board_test_dialog import BoardTestDialog
from uniprog.gui.dialogs.bridge_dialog import BridgeDialog
from uniprog.gui.dialogs.driver_dialog import DriverDialog
from uniprog.gui.dialogs.eeprom_dialog import EepromDialog
from uniprog.gui.dialogs.first_run_dialog import FirstRunDialog, Step
from uniprog.gui.dialogs.hex_dialog import HexDialog
from uniprog.gui.dialogs.option_bytes_dialog import OptionBytesDialog
from uniprog.gui.dialogs.serial_dialog import SerialDialog
from uniprog.gui.dialogs.tools_dialog import ToolsDialog
from uniprog.gui.dialogs.uart_dialog import UartActions, UartDialog
from uniprog.gui.dialogs.update_dialog import UpdateDialog
from uniprog.gui.dialogs.variant_dialog import VariantDialog
from uniprog.gui.pages.connection import ConnectionPage
from uniprog.gui.pages.log_page import LogPage
from uniprog.gui.pages.operations import OperationsPage
from uniprog.gui.widgets.target_panel import TargetPanel
from uniprog.gui.worker import Background
from uniprog.hw import ft_eeprom, pins, variant
from uniprog.hw.board import BoardProvider, DeviceInfo
from uniprog.hw.sim import SimProvider
from uniprog.hw.uart import soft
from uniprog.storage import applog, joblog, paths, presets
from uniprog.storage import settings as settings_store
from uniprog.storage.settings import Settings
from uniprog.targets.model import Preset, Profile
from uniprog.tools import esptool, locate, stm32_options, wdi
from uniprog.update import velopack as updater

log = logging.getLogger(__name__)
tool_log = logging.getLogger("uniprog.tool")


TOOLS_STATE_TTL_S = 15.0


class MainWindow(QMainWindow):
    def __init__(
        self,
        profiles: list[Profile],
        settings: Settings,
        settings_path: Path | None = None,
        simulated: bool = False,
        profile_errors: int = 0,
        provider: BoardProvider | None = None,
    ) -> None:
        super().__init__()
        self.simulated = simulated
        self.settings = settings
        self.settings_path = settings_path
        self.preset: Preset | None = None
        self.preset_modified = False
        self._loading_preset = False
        self.provider = provider
        self.device_state = DeviceState.NONE
        self.device_serial = ""
        self.lines: int | None = None
        self.busy = False
        self.hex_dialogs: list[HexDialog] = []
        self.eeprom_images: dict[str, bytes] = {}
        self.eeprom_errors: dict[str, str] = {}
        self.eeprom_dialog: EepromDialog | None = None
        self.test_dialog: BoardTestDialog | None = None
        self.last_board_test = ""
        self.first_run_dialog: FirstRunDialog | None = None
        self._tools_cache: tuple[float, dict[str, locate.ToolInfo | None]] | None = None
        self.variant_dialog: VariantDialog | None = None
        self.uart_dialog: UartDialog | None = None
        self.bridge_dialog: BridgeDialog | None = None
        self.last_uart_loopback = ""
        self._hinted: set[tuple[str, str]] = set()
        self.scan_box: QMessageBox | None = None
        self.last_request: operations.OperationRequest | None = None
        self.serial_runner: serial.SerialRunner | None = None
        self.engine_choice: dict[str, str] = {}
        """Engine chosen per profile when no preset decides (WF-41)."""
        self.serial_dialog: SerialDialog | None = None
        self.serial_timer = QTimer(self)
        self.serial_timer.setInterval(100)
        self.serial_timer.timeout.connect(self._serial_tick)
        self.options_dialog: OptionBytesDialog | None = None

        self.device_label = QLabel(texts.DEVICE_NONE)
        self.vref_label = QLabel()
        self.i2c_label = QLabel()
        self.mode_label = QLabel()
        self.variant_label = QLabel()
        device_bar = QWidget()
        bar = QHBoxLayout(device_bar)
        bar.setContentsMargins(6, 4, 6, 4)
        for widget in (
            self.device_label,
            self.variant_label,
            self.vref_label,
            self.i2c_label,
            self.mode_label,
        ):
            bar.addWidget(widget)
            bar.addSpacing(18)
        bar.addStretch(1)
        # Fixed width for the longest (bold) indicator text: the bar does not jump and the
        # label is not clipped when the style changes to bold.
        bold = QFont(self.vref_label.font())
        bold.setBold(True)
        metrics = QFontMetrics(bold)
        for label, name in (
            (self.vref_label, texts.INDICATOR_VREF),
            (self.i2c_label, texts.INDICATOR_I2C_VCC),
        ):
            states = (texts.INDICATOR_PRESENT, texts.INDICATOR_ABSENT, texts.INDICATOR_UNKNOWN)
            width = max(
                metrics.horizontalAdvance(f"{name} {texts.INDICATOR_ON} {state}")
                for state in states
            )
            label.setMinimumWidth(width + 4)

        self.target_panel = TargetPanel(profiles)
        self.connection_page = ConnectionPage()
        self.operations_page = OperationsPage()
        self.log_page = LogPage()
        self.tabs = QTabWidget()
        self.tabs.addTab(self.connection_page, texts.TAB_CONNECTION)
        self.tabs.addTab(self.operations_page, texts.TAB_OPERATIONS)
        self.tabs.addTab(self.log_page, texts.TAB_LOG)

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

        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setMaximumWidth(240)
        self.progress.setTextVisible(True)
        self.progress.hide()
        self.cancel_button = QPushButton(texts.CANCEL)
        self.cancel_button.hide()
        self.cancel_button.setShortcut(QKeySequence(Qt.Key.Key_Escape))
        self.statusBar().addPermanentWidget(self.progress)
        self.statusBar().addPermanentWidget(self.cancel_button)
        self.statusBar().showMessage(texts.READY)

        self.bridge = EventBridge(self)
        self.bridge.received.connect(self.handle_event)
        self.device: DeviceService | None = None
        if provider is not None:
            self.device = DeviceService(provider, self.bridge.post, joblog.append)

        self._build_menus()
        self.target_panel.selection_changed.connect(self._on_selection_changed)
        self.operations_page.run_requested.connect(self.run_operation)
        self.operations_page.engine_selected.connect(self.select_engine)
        self.operations_page.values_changed.connect(self._mark_modified)
        self.cancel_button.clicked.connect(self.cancel_operation)
        if profile_errors:
            self.statusBar().showMessage(texts.PROFILES_FAILED.format(count=profile_errors))

        self._restore_state()
        self._update_device_bar()
        self._update_title()
        if self.device is not None:
            self.device.start()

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

        menu_programmer = self.menuBar().addMenu(texts.MENU_PROGRAMMER)
        refresh = menu_programmer.addAction(texts.ACTION_REFRESH)
        refresh.triggered.connect(lambda: self.device.refresh() if self.device else None)
        if isinstance(self.provider, SimProvider):
            menu_programmer.addSeparator()
            self.action_sim_vref = menu_programmer.addAction(texts.ACTION_SIM_VREF)
            self.action_sim_vref.setCheckable(True)
            self.action_sim_vref.toggled.connect(lambda on: self.set_sim_input(pins.VREF_OK, on))
            self.action_sim_i2c = menu_programmer.addAction(texts.ACTION_SIM_I2C)
            self.action_sim_i2c.setCheckable(True)
            self.action_sim_i2c.toggled.connect(lambda on: self.set_sim_input(pins.I2C_VCC_OK, on))
            scenario_menu = menu_programmer.addMenu(texts.ACTION_SIM_SCENARIO)
            group = QActionGroup(self)
            for value, label in texts.SIM_SCENARIOS:
                action = scenario_menu.addAction(label)
                action.setCheckable(True)
                action.setChecked(value == os.environ.get("UNIPROG_FAKE_SCENARIO", "ok"))
                action.triggered.connect(
                    lambda _=False, v=value: os.environ.__setitem__("UNIPROG_FAKE_SCENARIO", v)
                )
                group.addAction(action)

        menu_programmer.addSeparator()
        menu_programmer.addAction(texts.ACTION_EEPROM).triggered.connect(self.open_eeprom)
        menu_programmer.addAction(texts.ACTION_BOARD_TEST).triggered.connect(self.open_board_test)
        menu_programmer.addAction(texts.ACTION_VARIANT).triggered.connect(self.open_variant)
        menu_programmer.addAction(texts.ACTION_UART).triggered.connect(self.open_uart)
        menu_programmer.addAction(texts.ACTION_BRIDGE).triggered.connect(self.open_bridge)
        menu_programmer.addAction(texts.ACTION_SERIAL).triggered.connect(self.open_serial)
        menu_programmer.addAction(texts.ACTION_DRIVER_HELP).triggered.connect(self.show_driver_help)

        menu_tools = self.menuBar().addMenu(texts.MENU_TOOLS)
        manager_action = menu_tools.addAction(texts.ACTION_TOOLS_MANAGER)
        manager_action.triggered.connect(self.open_tools_dialog)
        info = menu_tools.addAction(texts.ACTION_TOOLS_INFO)
        info.triggered.connect(self._show_tools)

        menu_help = self.menuBar().addMenu(texts.MENU_HELP)
        updates = menu_help.addAction(texts.ACTION_CHECK_UPDATES)
        updates.triggered.connect(lambda: self.check_updates(silent=False))
        first_run = menu_help.addAction(texts.ACTION_FIRST_RUN)
        first_run.triggered.connect(self.open_first_run)
        report = menu_help.addAction(texts.ACTION_DIAG_REPORT)
        report.triggered.connect(self._save_report_interactive)
        about = menu_help.addAction(texts.ACTION_ABOUT)
        about.triggered.connect(self.open_about)

    def _fill_recent_menu(self) -> None:
        self.recent_menu.clear()
        if not self.settings.recent_presets:
            empty = self.recent_menu.addAction(texts.RECENT_EMPTY)
            empty.setEnabled(False)
            return
        for path_text in self.settings.recent_presets:
            action = self.recent_menu.addAction(path_text)
            action.triggered.connect(lambda _=False, p=path_text: self.open_preset(Path(p)))

    # --- tools --------------------------------------------------------------------

    def resolve_tool(self, name: str) -> locate.ToolInfo | None:
        if self.simulated:
            return locate.find_tool(name, simulated=True)
        return locate.find_tool(name, self.settings.tool_paths.get(name, ""))

    def open_tools_dialog(self) -> ToolsDialog:
        dialog = ToolsDialog(self.settings, self.simulated, parent=self)
        dialog.finished.connect(lambda _=0: setattr(self, "_tools_cache", None))
        dialog.open()
        self.tools_dialog = dialog
        return dialog

    def open_about(self) -> AboutDialog:
        dialog = AboutDialog(self.tools_summary(), self)
        dialog.open()
        self.about_dialog = dialog
        return dialog

    def check_updates(self, silent: bool) -> None:
        """Check GitHub Releases in the background (WF-92); silent = start-up check."""
        if not updater.updates_supported():
            if not silent:
                QMessageBox.information(self, texts.UPDATE_TITLE, texts.UPDATE_UNSUPPORTED)
            return

        def found(update: updater.UpdateCheck | None) -> None:
            if update is None:
                if not silent:
                    QMessageBox.information(self, texts.UPDATE_TITLE, texts.UPDATE_NONE)
                return
            button = QPushButton(texts.UPDATE_AVAILABLE_BUTTON.format(version=update.available))
            button.clicked.connect(lambda: UpdateDialog(update, self).open())
            self.statusBar().addPermanentWidget(button)
            if not silent:
                UpdateDialog(update, self).open()

        def failed(exc: Exception) -> None:
            if not silent:
                QMessageBox.warning(
                    self, texts.UPDATE_TITLE, texts.UPDATE_FAILED.format(message=exc)
                )

        self.update_task = Background(lambda _p: updater.check(), found, failed).start()

    def tools_summary(self) -> str:
        lines = []
        for spec in locate.TOOLS.values():
            info = self.resolve_tool(spec.name)
            if info is None:
                state = texts.TOOL_NOT_FOUND
            else:
                state = texts.TOOL_FOUND.format(
                    version=info.version_text,
                    source=texts.TOOL_SOURCES.get(info.source, info.source),
                    path=info.command[-1],
                )
            lines.append(texts.TOOLS_INFO_LINE.format(tool=spec.title, state=state))
        return "\n".join(lines)

    # --- first run (doc/app/interfejs.md, 5) ---------------------------------------------

    def open_first_run(self) -> FirstRunDialog:
        steps = [
            Step(
                *texts.FIRST_RUN_DRIVER,
                self._driver_state,
                self.show_driver_help,
                texts.FIRST_RUN_OPEN,
            ),
            Step(
                *texts.FIRST_RUN_EEPROM, self._eeprom_state, self.open_eeprom, texts.FIRST_RUN_OPEN
            ),
            Step(
                *texts.FIRST_RUN_TEST,
                self._board_test_state,
                self.open_board_test,
                texts.FIRST_RUN_OPEN,
            ),
            Step(
                *texts.FIRST_RUN_VARIANT,
                self._variant_state,
                self.open_variant,
                texts.FIRST_RUN_OPEN,
            ),
            Step(
                *texts.FIRST_RUN_TOOLS,
                self._tools_state,
                self.open_tools_dialog,
                texts.FIRST_RUN_OPEN,
            ),
        ]
        dialog = FirstRunDialog(steps, self.settings.show_first_run, self._first_run_closed, self)
        dialog.show()
        self.first_run_dialog = dialog
        return dialog

    def _first_run_closed(self, show_on_start: bool) -> None:
        self.first_run_dialog = None
        if show_on_start != self.settings.show_first_run:
            self.settings.show_first_run = show_on_start
            self._save_settings()

    def _driver_state(self) -> tuple[str, bool | None]:
        info = self.current_device()
        if info is None:
            return texts.FIRST_RUN_NO_DEVICE, None
        if not info.configured:
            return texts.FIRST_RUN_UNCONFIGURED, False
        if not info.driver_ok:
            return texts.FIRST_RUN_DRIVER_MISSING, False
        return texts.FIRST_RUN_DRIVER_OK.format(serial=info.serial), True

    def _eeprom_state(self) -> tuple[str, bool | None]:
        info = self.current_device()
        if info is None:
            return texts.FIRST_RUN_NO_DEVICE, None
        data = self.eeprom_images.get(info.serial)
        if data is None:
            return texts.FIRST_RUN_EEPROM_UNREAD, None
        checks = ft_eeprom.compare(ft_eeprom.decode(data))
        bad = [c.field for c in checks if c.critical and not c.ok]
        if bad:
            return texts.FIRST_RUN_EEPROM_BAD.format(fields=", ".join(bad)), False
        return texts.FIRST_RUN_EEPROM_OK, True

    def _board_test_state(self) -> tuple[str, bool | None]:
        info = self.current_device()
        if info is None:
            return texts.FIRST_RUN_NO_DEVICE, None
        found = sorted(paths.logs_dir().glob(f"board-test-{info.serial}-*.json"))
        if not found:
            return texts.FIRST_RUN_TEST_NONE, None
        stamp = found[-1].stem.rsplit("-", 2)[-2]
        date = f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}" if len(stamp) == 8 else stamp
        return texts.FIRST_RUN_TEST_DONE.format(date=date), True

    def _variant_state(self) -> tuple[str, bool | None]:
        info = self.current_device()
        if info is None:
            return texts.FIRST_RUN_NO_DEVICE, None
        effective = self.effective_variant(info.serial)
        if effective is None:
            return texts.FIRST_RUN_VARIANT_UNKNOWN, False
        return texts.FIRST_RUN_VARIANT_STATE.format(value=texts.VARIANT_BAR[effective.value]), True

    def _tools_state(self) -> tuple[str, bool | None]:
        # Tool detection starts the tools (--version): cached between dialog refreshes.
        now = time.monotonic()
        if self._tools_cache is None or now - self._tools_cache[0] > TOOLS_STATE_TTL_S:
            found = {name: self.resolve_tool(name) for name in ("openocd", "openfpgaloader")}
            self._tools_cache = (now, found)
        found = self._tools_cache[1]
        text = texts.FIRST_RUN_TOOLS_STATE.format(
            openocd=found["openocd"].version_text
            if found["openocd"]
            else texts.FIRST_RUN_TOOL_MISSING,
            fpga=(
                found["openfpgaloader"].version_text
                if found["openfpgaloader"]
                else texts.FIRST_RUN_TOOL_MISSING
            ),
        )
        return text, all(found.values())

    def _show_tools(self) -> None:
        QMessageBox.information(self, texts.ACTION_TOOLS_INFO, self.tools_summary())

    # --- device -------------------------------------------------------------------

    def set_sim_input(self, mask: int, present: bool) -> None:
        if isinstance(self.provider, SimProvider) and self.device is not None:
            board = self.provider.board
            self.device.call(lambda: board.set_input(mask, present))

    def handle_event(self, event: Event) -> None:
        match event:
            case StateChanged():
                self.device_state = event.state
                self.device_serial = event.serial
                if event.state is not DeviceState.IDLE:
                    self.lines = None if event.state is DeviceState.NONE else self.lines
                if event.message:
                    self.log_page.add("uniprog", event.message, "warning")
                self._update_device_bar()
                self._device_hints()
                if event.state is DeviceState.IDLE and event.serial not in self.eeprom_images:
                    self.request_eeprom()
            case LinesChanged():
                self.lines = event.value
                self._update_device_bar()
                if self.serial_runner is not None:
                    self.serial_runner.lines(event.vref_ok)
                if self.test_dialog is not None:
                    self.test_dialog.set_lines(event.value)
            case EepromRead():
                self._eeprom_read(event)
            case EepromWritten():
                self._eeprom_written(event)
            case BoardTestState():
                if self.test_dialog is not None:
                    self.test_dialog.state_applied(
                        event.value, event.outputs, event.ok, event.message
                    )
            case VariantDetected():
                self._variant_detected(event)
            case UartState():
                self._uart_state(event)
            case BridgeState():
                self._bridge_state(event)
            case UartData():
                if self.uart_dialog is not None:
                    self.uart_dialog.uart_data(event.data)
            case UartLoopback():
                self.last_uart_loopback = uart.summary(event.results)
                self.log_page.add("uniprog", self.last_uart_loopback)
                if self.uart_dialog is not None:
                    self.uart_dialog.loopback_done(event.results)
            case JobStarted():
                self.busy = True
                self.progress.setValue(0)
                self.progress.show()
                self.cancel_button.show()
                self.statusBar().showMessage(texts.JOB_RUNNING.format(title=event.title))
                self.log_page.add("uniprog", texts.JOB_RUNNING.format(title=event.title))
                self._update_device_bar()
            case JobProgress():
                self.progress.setValue(int(event.fraction * 1000))
                if event.text:
                    self.progress.setFormat(f"{event.text} %p%")
            case LogLine():
                self.log_page.add(event.source, event.text, event.level)
                tool_log.log(
                    getattr(logging, event.level.upper(), logging.INFO),
                    "[%s] %s",
                    event.source,
                    event.text,
                )
            case JobFinished():
                self.busy = False
                self.progress.hide()
                self.cancel_button.hide()
                if event.ok:
                    text = texts.JOB_OK.format(title=event.title, duration=event.duration_s)
                elif event.cancelled:
                    text = texts.JOB_CANCELLED.format(title=event.title)
                else:
                    text = texts.JOB_FAILED.format(title=event.title, message=event.message)
                    self.tabs.setCurrentWidget(self.log_page)
                self.statusBar().showMessage(text)
                self._update_device_bar()
                if event.ok and self.serial_runner is None:
                    self._show_results(event.title)
                if self.serial_runner is not None:
                    self.serial_runner.job_finished(event.ok and not event.cancelled, event.message)

    # --- bring-up: driver hints, EEPROM, board test, diagnostics ---------------------

    def current_device(self) -> DeviceInfo | None:
        if self.device is None:
            return None
        return next((d for d in self.device.devices if d.serial == self.device_serial), None)

    def _device_hints(self) -> None:
        """Explain a device without WinUSB or without the EEPROM configuration (WF-02, WF-05)."""
        info = self.current_device()
        if info is None:
            return
        if not info.configured:
            key, text = (info.serial, "unconfigured"), texts.UNCONFIGURED_STATUS
        elif not info.driver_ok:
            key, text = (info.serial, "driver"), texts.DRIVER_STATUS
        else:
            return
        self.statusBar().showMessage(text)
        if key not in self._hinted:
            self._hinted.add(key)
            self.log_page.add("uniprog", text, "warning")

    def show_driver_help(self) -> DriverDialog:
        """Programator -> Sterownik USB: state, installation with wdi-simple, Zadig."""
        exe = wdi.find()
        installer = (lambda: wdi.install(exe)) if exe is not None else None
        if self.simulated:
            installer = self.sim_driver_installer
        dialog = DriverDialog(self.current_device(), installer, self._driver_installed, self)
        dialog.show()
        return dialog

    def sim_driver_installer(self) -> wdi.InstallResult:
        """Demonstration mode: no system change."""
        return wdi.InstallResult(True, 0, wdi.describe(0), "simulated wdi-simple")

    def _driver_installed(self, result: wdi.InstallResult) -> None:
        level = "info" if result.ok else "error"
        self.log_page.add("uniprog", texts.DRIVER_LOG.format(message=result.message), level)
        if result.log:
            self.log_page.add("wdi-simple", result.log.strip(), "debug")
        if self.device is not None:
            self.device.refresh()

    def request_eeprom(self) -> None:
        if self.device is not None:
            self.device.read_eeprom()

    def _eeprom_read(self, event: EepromRead) -> None:
        if event.data is None:
            self.eeprom_errors[event.serial] = event.message
            if self.eeprom_dialog is not None and self.eeprom_dialog.serial == event.serial:
                self.eeprom_dialog.show_error(event.message)
            return
        first = event.serial not in self.eeprom_images
        self.eeprom_images[event.serial] = event.data
        self.eeprom_errors.pop(event.serial, None)
        checks = ft_eeprom.compare(ft_eeprom.decode(event.data))
        if self.eeprom_dialog is not None and self.eeprom_dialog.serial == event.serial:
            self.eeprom_dialog.set_data(event.data)
        if first:
            bad = [c.field for c in checks if c.critical and not c.ok]
            if bad:
                text = texts.EEPROM_WARNING_LOG.format(serial=event.serial, fields=", ".join(bad))
                self.log_page.add("uniprog", text, "warning")
                self.statusBar().showMessage(text)
            else:
                self.log_page.add("uniprog", texts.EEPROM_OK_LOG.format(serial=event.serial))

    def write_eeprom(self, image: bytes) -> None:
        if self.device is not None:
            self.device.write_eeprom(image, paths.app_dir() / "eeprom-backup")

    def _eeprom_written(self, event: EepromWritten) -> None:
        if event.data is not None:
            self.eeprom_images[event.serial] = event.data
        if self.eeprom_dialog is not None and self.eeprom_dialog.serial == event.serial:
            self.eeprom_dialog.write_done(event.ok, event.message, event.backup, event.data)
        if not event.ok:
            text = texts.EEPROM_WRITE_FAILED.format(message=event.message)
            self.log_page.add("uniprog", text, "error")
            self.statusBar().showMessage(text)
            return
        new_serial = ft_eeprom.decode(event.data).serial if event.data else ""
        if new_serial and new_serial != event.serial and event.serial in self.settings.programmers:
            # Board settings (variant) follow the board to its new serial number.
            self.settings.programmers.setdefault(
                new_serial, dict(self.settings.programmers[event.serial])
            )
            self._save_settings()
        self.log_page.add(
            "uniprog",
            texts.EEPROM_WRITE_LOG.format(
                serial=event.serial, serial_new=new_serial or "-", backup=event.backup
            ),
        )

    def open_eeprom(self) -> EepromDialog | None:
        if self.device is None or self.device_state is not DeviceState.IDLE:
            QMessageBox.information(self, texts.EEPROM_TITLE, texts.NO_DEVICE_FOR_ACTION)
            return None
        dialog = EepromDialog(
            self.device_serial,
            self.request_eeprom,
            self,
            request_write=self.write_eeprom,
            known_serials=[*self.settings.programmers, *(d.serial for d in self.device.devices)],
        )
        self.eeprom_dialog = dialog
        dialog.finished.connect(lambda _=0: setattr(self, "eeprom_dialog", None))
        data = self.eeprom_images.get(self.device_serial)
        if data is not None:
            dialog.set_data(data)
        dialog.reread()
        dialog.show()
        return dialog

    def open_board_test(self) -> BoardTestDialog | None:
        device = self.device
        if device is None or self.device_state is not DeviceState.IDLE or self.busy:
            QMessageBox.information(self, texts.TEST_TITLE, texts.NO_DEVICE_FOR_ACTION)
            return None
        dialog = BoardTestDialog(
            self.device_serial,
            device.apply_test_state,
            self,
            save_report=lambda: self._save_report_from_test(dialog),
        )
        if self.lines is not None:
            dialog.set_lines(self.lines)
        self.test_dialog = dialog
        dialog.finished.connect(lambda _=0: self._board_test_closed(dialog))
        dialog.show()
        return dialog

    def _board_test_closed(self, dialog: BoardTestDialog) -> None:
        if self.device is not None:
            self.device.end_test()
        self.test_dialog = None
        if not dialog.has_results():
            # reopened and closed without entering anything: keep the previous run
            self.log_page.add("uniprog", texts.TEST_EMPTY_LOG.format(serial=dialog.serial))
            return
        self.last_board_test = dialog.report()
        counts = board_test.summary(dialog.results)
        summary = ", ".join(f"{k}: {v}" for k, v in counts.items() if v)
        self.log_page.add(
            "uniprog", texts.TEST_SUMMARY_LOG.format(serial=dialog.serial, summary=summary)
        )
        try:
            path = board_test.save(paths.logs_dir(), dialog.serial, dialog.results)
        except OSError as exc:
            log.warning("Board test results not saved: %s", exc)
            return
        self.log_page.add("uniprog", texts.TEST_SAVED.format(path=path))

    def _save_report_from_test(self, dialog: BoardTestDialog) -> None:
        if dialog.has_results():
            self.last_board_test = dialog.report()
        self._save_report_interactive()

    # --- board variant and UART (ADR 0015, ADR 0016) --------------------------------

    def variant_info(self, serial: str) -> tuple[variant.Variant, variant.Detection | None, str]:
        entry = self.settings.programmers.get(serial, {})
        try:
            setting = variant.Variant(entry.get("variant", "auto"))
        except ValueError:
            setting = variant.Variant.AUTO
        try:
            detected: variant.Detection | None = variant.Detection(entry["detected"])
        except (KeyError, ValueError):
            detected = None
        return setting, detected, entry.get("detected_at", "")

    def effective_variant(self, serial: str) -> variant.Variant | None:
        setting, detected, _ = self.variant_info(serial)
        return variant.effective(setting, detected)

    def _save_settings(self) -> None:
        try:
            settings_store.save(self.settings, self.settings_path)
        except OSError as exc:
            log.warning("Settings not saved: %s", exc)

    def _variant_detected(self, event: VariantDetected) -> None:
        result = texts.VARIANT_RESULTS[event.detection.value]
        self.log_page.add("uniprog", texts.VARIANT_LOG.format(serial=event.serial, result=result))
        when = datetime.now().astimezone().isoformat(timespec="seconds")
        if event.detection is not variant.Detection.NOT_POSSIBLE:
            entry = self.settings.programmer(event.serial)
            entry["detected"] = event.detection.value
            entry["detected_at"] = when
            self._save_settings()
        setting, detected, _ = self.variant_info(event.serial)
        if variant.mismatch(setting, detected):
            self.log_page.add(
                "uniprog",
                texts.VARIANT_MISMATCH.format(
                    serial=event.serial,
                    setting=texts.VARIANT_NAMES[setting.value],
                    detected=result,
                ),
                "warning",
            )
        if self.variant_dialog is not None and self.variant_dialog.serial == event.serial:
            self.variant_dialog.set_detection(event.detection, when)
        self._update_device_bar()

    def open_variant(self) -> VariantDialog | None:
        if not self.device_serial or self.device is None:
            QMessageBox.information(self, texts.VARIANT_TITLE, texts.NO_DEVICE_FOR_ACTION)
            return None
        serial = self.device_serial
        setting, detected, when = self.variant_info(serial)
        device = self.device
        dialog = VariantDialog(serial, setting, detected, when, device.detect_variant, self)
        self.variant_dialog = dialog

        def finished(result: int) -> None:
            self.variant_dialog = None
            if result == QDialog.DialogCode.Accepted:
                self.settings.programmer(serial)["variant"] = dialog.setting.value
                self._save_settings()
                self._update_device_bar()

        dialog.finished.connect(finished)
        dialog.show()
        return dialog

    def open_uart(self) -> UartDialog | None:
        device = self.device
        if device is None or self.device_state is not DeviceState.IDLE or self.busy:
            QMessageBox.information(self, texts.UART_TITLE, texts.NO_DEVICE_FOR_ACTION)
            return None
        effective = self.effective_variant(self.device_serial)
        base = effective is variant.Variant.BASE
        if base:
            warning = texts.UART_NO_R59.format(max=soft.MAX_BAUD)
        else:
            warning = texts.UART_UNKNOWN_VARIANT if effective is None else ""
        actions = UartActions(
            open=device.open_uart,
            close=device.close_uart,
            write=device.uart_write,
            set_baudrate=device.uart_set_baudrate,
            loopback=device.uart_loopback,
        )
        dialog = UartDialog(
            self.device_serial, actions, warning, self, software=base, software_forced=base
        )
        self.uart_dialog = dialog

        def finished(_result: int) -> None:
            self.uart_dialog = None

        dialog.finished.connect(finished)
        dialog.show()
        return dialog

    def open_bridge(self) -> BridgeDialog | None:
        device = self.device
        if self.bridge_dialog is not None:
            self.bridge_dialog.raise_()
            return self.bridge_dialog
        if device is None or self.device_state is not DeviceState.IDLE or self.busy:
            QMessageBox.information(self, texts.BRIDGE_TITLE, texts.NO_DEVICE_FOR_ACTION)
            return None
        effective = self.effective_variant(self.device_serial)
        base = effective is variant.Variant.BASE
        if base:
            warning = texts.UART_NO_R59.format(max=soft.MAX_BAUD)
        else:
            warning = texts.UART_UNKNOWN_VARIANT if effective is None else ""
        dialog = BridgeDialog(
            self.device_serial,
            device.open_bridge,
            device.close_bridge,
            warning,
            self,
            software=base,
            software_forced=base,
        )
        self.bridge_dialog = dialog

        def finished(_result: int) -> None:
            self.bridge_dialog = None

        dialog.finished.connect(finished)
        dialog.show()
        return dialog

    def _bridge_state(self, event: BridgeState) -> None:
        if event.message:
            level = "warning"
            text = texts.BRIDGE_REFUSED.format(message=event.message)
        elif event.open:
            level = "info"
            text = texts.BRIDGE_RUNNING.format(url=esptool.port_url(event.port))
        else:
            level, text = "info", texts.BRIDGE_STOPPED
        self.log_page.add("uniprog", text, level)
        if self.bridge_dialog is not None:
            self.bridge_dialog.bridge_state(event.open, event.port, event.message)

    def _uart_state(self, event: UartState) -> None:
        if event.message:
            self.log_page.add(
                "uniprog", texts.UART_REFUSED.format(message=event.message), "warning"
            )
        elif event.open:
            self.log_page.add(
                "uniprog",
                texts.UART_OPENED.format(
                    baud=event.baudrate, transport=texts.UART_TRANSPORT[event.software]
                ),
            )
        else:
            self.log_page.add("uniprog", texts.UART_CLOSED)
        if self.uart_dialog is not None:
            self.uart_dialog.uart_state(event.open, event.baudrate, event.message, event.software)

    def diagnostic_report(self) -> str:
        serial = self.device_serial
        data = diagnostics.DiagnosticData(
            simulated=self.simulated,
            state=self.device_state.value,
            serial=serial,
            devices=list(self.device.devices) if self.device is not None else [],
            lines=self.lines,
            eeprom=self.eeprom_images.get(serial),
            eeprom_error=self.eeprom_errors.get(serial, ""),
            board_test=self.last_board_test,
            tools=self.tools_summary(),
            log_file=applog.log_file(),
            variant=self._variant_report(serial),
            uart=self.last_uart_loopback,
        )
        return diagnostics.build(data)

    def _variant_report(self, serial: str) -> str:
        if not serial:
            return ""
        setting, detected, when = self.variant_info(serial)
        effective = variant.effective(setting, detected)
        found = texts.VARIANT_RESULTS[detected.value] if detected else "-"
        return (
            f"ustawienie: {setting.value}, wykrycie: {found} ({when or '-'}), "
            f"obowiązuje: {texts.VARIANT_NAMES[effective.value if effective else None]}"
        )

    def save_report(self, path: Path) -> None:
        path.write_text(self.diagnostic_report(), encoding="utf-8")

    def _save_report_interactive(self) -> None:
        default = f"uniprog-raport-{self.device_serial or 'brak'}.txt"
        default = default.replace(" ", "_").replace(":", "-")
        name, _ = QFileDialog.getSaveFileName(self, texts.DIAG_TITLE, default, texts.DIAG_FILTER)
        if not name:
            return
        try:
            self.save_report(Path(name))
        except OSError as exc:
            QMessageBox.warning(self, texts.DIAG_TITLE, str(exc))
            return
        self.statusBar().showMessage(texts.DIAG_SAVED.format(path=name))

    def _show_results(self, title: str) -> None:
        """Hex view after a memory read, address list after an I2C scan (WF-55)."""
        result = self.device.last_result if self.device else None
        if result is None:
            return
        data = result.results.get("data")
        if isinstance(data, bytes):
            dialog = HexDialog(title, data, self)
            dialog.finished.connect(lambda _=0, d=dialog: self.hex_dialogs.remove(d))
            self.hex_dialogs.append(dialog)
            dialog.show()
        state = result.results.get("options")
        if isinstance(state, stm32_options.OptionState):
            self._show_options(state)
        found = result.results.get("scan")
        if isinstance(found, list):
            text = (
                texts.SCAN_RESULT.format(found=", ".join(f"0x{a:02X}" for a in found))
                if found
                else texts.SCAN_NONE
            )
            box = QMessageBox(QMessageBox.Icon.Information, texts.SCAN_TITLE, text, parent=self)
            box.open()
            self.scan_box = box

    def _show_options(self, state: stm32_options.OptionState) -> None:
        request = self.last_request
        family = request.family if request else None
        family_id = family.id if family else ""
        family_name = family.name if family else state.driver
        if self.options_dialog is not None and self.options_dialog.family_id == family_id:
            self.options_dialog.set_state(state)
            self.options_dialog.raise_()
            return
        dialog = OptionBytesDialog(state, family_id, family_name, self.write_options, self)
        dialog.finished.connect(lambda _=0: setattr(self, "options_dialog", None))
        self.options_dialog = dialog
        dialog.show()

    def write_options(self, state: stm32_options.OptionState, value: int) -> bool:
        """Option bytes write with the selection of the read (WF-23)."""
        if self.last_request is None:
            return False
        request = dataclasses.replace(
            self.last_request,
            operation="option-bytes-write",
            file=None,
            option_state=state,
            option_value=value,
        )
        return self.run_operation(request)

    def _update_device_bar(self) -> None:
        state_text = texts.DEVICE_STATES[self.device_state.value]
        text = state_text.format(serial=self.device_serial)
        if self.simulated:
            text += texts.SIM_SUFFIX
        self.device_label.setText(text)
        effective = self.effective_variant(self.device_serial) if self.device_serial else None
        self.variant_label.setText(texts.VARIANT_BAR[effective.value if effective else None])
        for label, name, mask in (
            (self.vref_label, texts.INDICATOR_VREF, pins.VREF_OK),
            (self.i2c_label, texts.INDICATOR_I2C_VCC, pins.I2C_VCC_OK),
        ):
            if self.lines is None:
                label.setStyleSheet("")
                label.setText(f"{name} {texts.INDICATOR_OFF} {texts.INDICATOR_UNKNOWN}")
            elif self.lines & mask:
                label.setStyleSheet("color: #2e7d32; font-weight: bold;")
                label.setText(f"{name} {texts.INDICATOR_ON} {texts.INDICATOR_PRESENT}")
            else:
                label.setStyleSheet("color: #757575;")
                label.setText(f"{name} {texts.INDICATOR_OFF} {texts.INDICATOR_ABSENT}")
        ready = self.device_state is DeviceState.IDLE
        self.operations_page.set_device(ready, self.busy, self.lines)

    def run_operation(self, request: operations.OperationRequest) -> bool:
        if self.device is None:
            return False
        if request.engine in operations.UART_ENGINES:
            # ADR 0016: hardware transport unless the board is known to lack R59.
            request.uart_software = (
                self.effective_variant(self.device_serial) is variant.Variant.BASE
            )
        try:
            job = operations.build_job(request, self.resolve_tool)
        except ProfileError as exc:
            QMessageBox.warning(self, texts.OP_ERROR_TITLE, exc.message)
            return False
        if not self.device.submit(job):
            self.statusBar().showMessage(texts.JOB_REJECTED)
            return False
        self.last_request = request
        self.busy = True
        self._update_device_bar()
        return True

    # --- serial mode (WF-80) -----------------------------------------------------------

    def serial_requests(self, ids: list[str]) -> list[operations.OperationRequest]:
        """Requests of the serial sequence: the preset ``[[sequence]]`` (file keys resolved
        against the preset) or the operations ``ids`` with the Operations tab settings."""
        page = self.operations_page
        if self.preset is not None and self.preset.sequence:
            requests = []
            for item in self.preset.sequence:
                operation = str(item.get("operation", ""))
                key = str(item.get("file", ""))
                file = presets.resolve_file(self.preset, key) if key in self.preset.files else None
                requests.append(page.build_request(operation, file))
            return requests
        return [page.build_request(operation) for operation in ids]

    def open_serial(self) -> SerialDialog | None:
        profile = self.target_panel.profile()
        if self.device is None or profile is None:
            QMessageBox.information(self, texts.SERIAL_TITLE, texts.SERIAL_NOT_READY)
            return None
        if self.serial_dialog is not None:
            self.serial_dialog.raise_()
            return self.serial_dialog
        from_preset = bool(self.preset is not None and self.preset.sequence)
        if from_preset:
            assert self.preset is not None
            ids = [str(item.get("operation", "")) for item in self.preset.sequence]
        else:
            ids = [op for op in profile.operations if op not in texts.SERIAL_EXCLUDED]
        choices = [(op, operations.OPERATION_TITLES.get(op, op)) for op in ids]
        dialog = SerialDialog(choices, from_preset, self.start_serial, self.stop_serial, self)
        self.serial_dialog = dialog
        if self.serial_runner is not None:
            dialog.update_state(self.serial_runner)

        def finished(_result: int) -> None:
            self.serial_dialog = None

        dialog.finished.connect(finished)
        dialog.show()
        return dialog

    def start_serial(self, ids: list[str]) -> bool:
        device = self.device
        if device is None or self.device_state is not DeviceState.IDLE or self.busy:
            QMessageBox.information(self, texts.SERIAL_TITLE, texts.SERIAL_NOT_READY)
            return False
        try:
            requests = self.serial_requests(ids)
            if not requests:
                raise ProfileError(texts.SERIAL_NO_OPERATIONS)
            for request in requests:  # validate the whole sequence before the first board
                operations.build_job(request, self.resolve_tool)
        except ProfileError as exc:
            QMessageBox.warning(self, texts.SERIAL_TITLE, exc.message)
            return False
        for request in requests:
            if not self.operations_page.confirm(request.operation):
                return False

        def submit(request: operations.OperationRequest) -> bool:
            if self.device is None:
                return False
            try:
                job = operations.build_job(request, self.resolve_tool)
            except ProfileError as exc:
                self.log_page.add("uniprog", exc.message, "error")
                return False
            if not self.device.submit(job):
                return False
            self.busy = True
            return True

        steps = [
            serial.SerialStep(
                operations.OPERATION_TITLES.get(r.operation, r.operation),
                functools.partial(submit, r),
            )
            for r in requests
        ]
        record = {"programmer": self.device_serial, "profile": requests[0].profile.id}
        self.serial_runner = serial.SerialRunner(
            steps, self._serial_changed, serial.serial_log_file(), record
        )
        self.serial_runner.start(bool(self.lines is not None and self.lines & pins.VREF_OK))
        self.serial_timer.start()
        return True

    def stop_serial(self) -> None:
        if self.serial_runner is not None:
            self.serial_runner.stop()

    def _serial_tick(self) -> None:
        if self.serial_runner is not None:
            self.serial_runner.tick()

    def _serial_changed(self, runner: serial.SerialRunner) -> None:
        if runner.phase is serial.Phase.WAIT_REMOVAL and runner.stats.results:
            last = runner.stats.results[-1]
            if last.number > getattr(self, "_serial_logged", 0):
                self._serial_logged = last.number
                self.log_page.add(
                    "uniprog",
                    texts.SERIAL_LOG.format(
                        number=last.number,
                        result="OK" if last.ok else texts.SERIAL_ERROR,
                        message=f": {last.message}" if last.message else "",
                    ),
                    "info" if last.ok else "error",
                )
        if self.serial_dialog is not None:
            self.serial_dialog.update_state(runner)
        if runner.phase is serial.Phase.STOPPED:
            self.serial_timer.stop()
            self.serial_runner = None

    def cancel_operation(self) -> None:
        if self.device is not None and self.busy:
            self.device.cancel()

    # --- selection ----------------------------------------------------------------

    def _on_selection_changed(self) -> None:
        profile = self.target_panel.profile()
        connector_id = self.target_panel.connector_id()
        self.connection_page.show_target(profile, connector_id)
        family = profile.family(self.target_panel.family_id()) if profile else None
        engine = self._engine(profile)
        self.operations_page.set_target(profile, family, connector_id, engine)
        mode = texts.MODE_NAMES.get(profile.interface.value, "") if profile else ""
        self.mode_label.setText(texts.MODE_LABEL.format(mode=mode) if mode else "")
        self._mark_modified()
        self._update_device_bar()

    def select_engine(self, engine: str) -> None:
        profile = self.target_panel.profile()
        if profile is None or engine not in profile.engines:
            return
        self.engine_choice[profile.id] = engine
        if self.preset is not None:
            self.preset.engine = engine
        self._on_selection_changed()

    def _engine(self, profile: Profile | None) -> str:
        if profile is None:
            return ""
        if self.preset is not None and self.preset.engine in profile.engines:
            return self.preset.engine
        chosen = self.engine_choice.get(profile.id, "")
        return chosen if chosen in profile.engines else profile.engines[0]

    def _mark_modified(self) -> None:
        if self.preset is not None and not self._loading_preset:
            self.preset_modified = True
        self._update_title()

    def _update_title(self) -> None:
        name = self.preset.name if self.preset else ""
        self.setWindowTitle(
            texts.window_title(__version__, self.simulated, name, self.preset_modified)
        )
        self.target_panel.set_preset_name(name, self.preset_modified)
        self.operations_page.preset_name = str(self.preset.path or "") if self.preset else ""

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
        previous = self.preset
        self.preset = preset
        try:
            found = self.target_panel.select(preset.profile, preset.family, preset.connector)
            if found:
                values = dict(preset.options)
                for key in ("file", "target_cfg"):
                    if key in preset.files:
                        values[key] = str(presets.resolve_file(preset, key))
                self.operations_page.apply_values(values)
        finally:
            self._loading_preset = False
        if not found:
            self.preset = previous
            QMessageBox.warning(
                self,
                texts.PRESET_LOAD_FAILED,
                texts.PRESET_UNKNOWN_PROFILE.format(profile=preset.profile),
            )
            return False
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
        preset = self.preset
        profile = self.target_panel.profile()
        if profile is not None:
            if preset.profile != profile.id or preset.engine not in profile.engines:
                preset.engine = self._engine(profile)
            preset.profile = profile.id
        preset.family = self.target_panel.family_id()
        preset.connector = self.target_panel.connector_id()
        values = self.operations_page.values()
        if preset.path is None or path is not None:
            preset.path = target
        for key in ("file", "target_cfg"):
            value = values.pop(key)
            if value:
                presets.set_file(preset, key, Path(value))
            else:
                preset.files.pop(key, None)
        preset.options.update(values)
        presets.save(preset, target)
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

    def shutdown(self) -> None:
        """Stop the device thread; the programmer returns to the default state (WN-04)."""
        self.serial_timer.stop()
        self.serial_runner = None
        if self.device is not None:
            self.device.cancel()
            self.device.stop()
            self.device = None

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
        self.shutdown()
        event.accept()
