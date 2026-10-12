"""Dialog "Aktualizacja": new version, release notes, install and restart (WF-92)."""

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from uniprog.gui import texts
from uniprog.gui.worker import Background
from uniprog.update import velopack as updater


class UpdateDialog(QDialog):
    def __init__(self, update: updater.UpdateCheck, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.update_info = update
        self.task: Background | None = None
        self.setWindowTitle(texts.UPDATE_TITLE)
        notes = QTextBrowser()
        notes.setMarkdown(update.notes or texts.UPDATE_NO_NOTES)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.hide()
        self.install = QPushButton(texts.UPDATE_INSTALL)
        later = QPushButton(texts.UPDATE_LATER)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.install)
        row.addWidget(later)
        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(texts.UPDATE_TEXT.format(current=update.current, available=update.available))
        )
        layout.addWidget(notes, 1)
        layout.addWidget(self.progress)
        layout.addLayout(row)
        self.install.clicked.connect(self._install)
        later.clicked.connect(self.reject)
        self.resize(600, 420)

    def _install(self) -> None:
        self.install.setEnabled(False)
        self.progress.show()

        def work(progress: object) -> None:
            assert callable(progress)
            updater.download_and_restart(self.update_info, lambda p: progress(p / 100, ""))

        self.task = Background(
            work,
            lambda _: None,
            lambda exc: self.install.setEnabled(True),
            lambda f, _t: self.progress.setValue(int(f * 100)),
        ).start()
