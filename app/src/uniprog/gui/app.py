"""QApplication set-up and start of the main window (doc/app/architektura.md 8)."""

import logging

from PySide6.QtWidgets import QApplication

from uniprog.gui.main_window import MainWindow
from uniprog.hw.board import BoardProvider, NoHardwareProvider
from uniprog.hw.sim import SimProvider
from uniprog.storage import applog, paths, settings
from uniprog.targets import loader

log = logging.getLogger(__name__)


def create_main_window(simulated: bool) -> MainWindow:
    user_settings = settings.load()
    profiles, errors = loader.load_all(paths.profiles_dir())
    for error in errors:
        log.warning("Profile error: %s (%s)", error.message, error.details)
    provider: BoardProvider = SimProvider() if simulated else NoHardwareProvider()
    return MainWindow(
        profiles=profiles,
        settings=user_settings,
        simulated=simulated,
        profile_errors=len(errors),
        provider=provider,
    )


def run(simulated: bool = False) -> int:
    applog.configure(settings.load().log_level_file)
    app = QApplication.instance() or QApplication([])
    window = create_main_window(simulated)
    window.show()
    code = app.exec()
    window.shutdown()
    return code
