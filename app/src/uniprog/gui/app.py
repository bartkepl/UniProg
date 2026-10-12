"""QApplication set-up and the M0 placeholder window."""

from PySide6.QtWidgets import QApplication, QLabel, QMainWindow

from uniprog import __version__
from uniprog.gui import texts


def create_main_window(simulated: bool) -> QMainWindow:
    window = QMainWindow()
    window.setWindowTitle(texts.window_title(__version__, simulated))
    window.setCentralWidget(QLabel(texts.SKELETON_PLACEHOLDER))
    window.resize(1100, 700)
    return window


def run(simulated: bool = False) -> int:
    app = QApplication.instance() or QApplication([])
    window = create_main_window(simulated)
    window.show()
    return app.exec()
