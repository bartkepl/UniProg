"""QApplication set-up and start of the main window (doc/app/architektura.md 8)."""

import logging

from PySide6.QtWidgets import QApplication

from uniprog.gui.main_window import MainWindow
from uniprog.storage import paths, settings
from uniprog.targets import loader

log = logging.getLogger(__name__)


def create_main_window(simulated: bool) -> MainWindow:
    profiles, errors = loader.load_all(paths.profiles_dir())
    for error in errors:
        log.warning("Profile error: %s (%s)", error.message, error.details)
    return MainWindow(
        profiles=profiles,
        settings=settings.load(),
        simulated=simulated,
        profile_errors=len(errors),
    )


def run(simulated: bool = False) -> int:
    logging.basicConfig(level=logging.INFO)
    app = QApplication.instance() or QApplication([])
    window = create_main_window(simulated)
    window.show()
    return app.exec()
