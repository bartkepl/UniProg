"""Dialog "Narzędzia": installed and latest versions, install, user paths (WF-90)."""

from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from uniprog.errors import UniprogError
from uniprog.gui import texts
from uniprog.gui.worker import Background
from uniprog.storage.settings import Settings
from uniprog.tools import locate, manager

COLUMNS = texts.TOOLS_COLUMNS


class ToolsDialog(QDialog):
    def __init__(
        self,
        settings: Settings,
        simulated: bool = False,
        http: manager.Http | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(texts.TOOLS_TITLE)
        self.settings = settings
        self.simulated = simulated
        self.http = http or manager.UrllibHttp()
        self.latest: dict[str, manager.Release | None] = {}
        self.tasks: list[Background] = []
        self.table = QTableWidget(len(locate.TOOLS), len(COLUMNS))
        self.table.setHorizontalHeaderLabels(list(COLUMNS))
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.hide()
        self.check_button = QPushButton(texts.TOOLS_CHECK)
        close = QPushButton(texts.HEX_CLOSE)
        bar = QHBoxLayout()
        bar.addWidget(self.check_button)
        bar.addStretch(1)
        bar.addWidget(close)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(texts.TOOLS_INFO))
        layout.addWidget(self.table)
        layout.addWidget(self.progress)
        layout.addWidget(self.status)
        layout.addLayout(bar)
        self.check_button.clicked.connect(self.check_latest)
        close.clicked.connect(self.accept)
        self.refresh()
        self.resize(900, 320)

    # --- table --------------------------------------------------------------------

    def refresh(self) -> None:
        for row, spec in enumerate(locate.TOOLS.values()):
            info = locate.find_tool(
                spec.name, self.settings.tool_paths.get(spec.name, ""), self.simulated
            )
            if info is None:
                installed = texts.TOOL_NOT_FOUND
                source = texts.NONE_MARK
            else:
                installed = info.version_text + ("" if info.version_ok else texts.TOOLS_TOO_OLD)
                source = f"{texts.TOOL_SOURCES.get(info.source, info.source)}: {info.command[-1]}"
            latest = self.latest.get(spec.name)
            latest_text = (
                latest.version
                if latest
                else ("?" if spec.name not in self.latest else texts.NONE_MARK)
            )
            for column, value in enumerate((spec.title, installed, latest_text, source)):
                self.table.setItem(row, column, QTableWidgetItem(value))
            self.table.setCellWidget(row, 4, self._actions(spec.name, latest, info))
        self.table.resizeColumnsToContents()

    def _actions(
        self, tool: str, latest: manager.Release | None, info: locate.ToolInfo | None
    ) -> QWidget:
        box = QWidget()
        layout = QHBoxLayout(box)
        layout.setContentsMargins(2, 0, 2, 0)
        if latest is not None:
            label = (
                texts.TOOLS_INSTALL
                if info is None or info.source != "manager"
                else texts.TOOLS_UPDATE
            )
            install = QPushButton(
                texts.TOOLS_INSTALL_VERSION.format(action=label, version=latest.version)
            )
            install.clicked.connect(lambda _=False, t=tool: self.install(t))
            layout.addWidget(install)
        choose = QPushButton(texts.TOOLS_CHOOSE)
        choose.clicked.connect(lambda _=False, t=tool: self.choose(t))
        layout.addWidget(choose)
        if self.settings.tool_paths.get(tool):
            clear = QPushButton(texts.TOOLS_CLEAR)
            clear.clicked.connect(lambda _=False, t=tool: self.clear_user_path(t))
            layout.addWidget(clear)
        if any(not i.active for i in manager.installed(tool)):
            remove = QPushButton(texts.TOOLS_REMOVE_OLD)
            remove.clicked.connect(lambda _=False, t=tool: self.remove_old(t))
            layout.addWidget(remove)
        return box

    # --- actions ------------------------------------------------------------------

    def check_latest(self) -> None:
        self.check_button.setEnabled(False)
        self.status.setText(texts.TOOLS_CHECKING)

        def work(_progress: object) -> tuple[dict[str, manager.Release | None], list[str]]:
            # one tool failing (network, rate limit) must not hide the other's result
            latest: dict[str, manager.Release | None] = {}
            errors: list[str] = []
            for name in locate.TOOLS:
                try:
                    latest[name] = manager.latest_release(name, self.http)
                except UniprogError as exc:
                    latest[name] = None
                    errors.append(f"{locate.TOOLS[name].title}: {exc.message}")
            return latest, errors

        self._start(work, self._latest_done, self._failed)

    def _latest_done(self, result: tuple[dict[str, manager.Release | None], list[str]]) -> None:
        latest, errors = result
        self.latest = latest
        self.check_button.setEnabled(True)
        failed = {e.split(":", 1)[0] for e in errors}
        missing = [
            locate.TOOLS[n].title
            for n, r in latest.items()
            if r is None and locate.TOOLS[n].title not in failed
        ]
        parts = [texts.TOOLS_NO_RELEASE.format(tools=", ".join(missing))] if missing else []
        parts += [texts.TOOLS_FAILED.format(message=e) for e in errors]
        self.status.setText(" ".join(parts) or texts.TOOLS_CHECKED)
        self.refresh()

    def install(self, tool: str) -> None:
        release = self.latest.get(tool)
        if release is None:
            return
        self.progress.setValue(0)
        self.progress.show()
        self.status.setText(texts.TOOLS_INSTALLING.format(tool=locate.TOOLS[tool].title))

        def work(progress: object) -> manager.Installed:
            assert callable(progress)
            return manager.install(release, self.http, progress)

        self._start(work, self._installed, self._failed, self._progress)

    def _installed(self, item: manager.Installed) -> None:
        self.progress.hide()
        self.settings.tool_paths.pop(item.tool, None)
        self.status.setText(
            texts.TOOLS_INSTALLED.format(tool=locate.TOOLS[item.tool].title, version=item.version)
        )
        self.refresh()

    def choose(self, tool: str) -> None:
        spec = locate.TOOLS[tool]
        path, _ = QFileDialog.getOpenFileName(
            self, texts.ACTION_TOOL_PATH.format(tool=spec.title), "", texts.TOOL_FILTER
        )
        if path:
            self.set_user_path(tool, Path(path))

    def set_user_path(self, tool: str, path: Path) -> None:
        self.settings.tool_paths[tool] = str(path)
        self.refresh()

    def clear_user_path(self, tool: str) -> None:
        self.settings.tool_paths.pop(tool, None)
        self.refresh()

    def remove_old(self, tool: str) -> None:
        removed = manager.remove_inactive(tool)
        self.status.setText(
            texts.TOOLS_REMOVED.format(versions=", ".join(removed) or texts.NONE_MARK)
        )
        self.refresh()

    # --- background ---------------------------------------------------------------

    def _start(self, work, on_done, on_error, on_progress=None) -> None:  # type: ignore[no-untyped-def]
        task = Background(work, on_done, on_error, on_progress)
        self.tasks.append(task)
        task.start()

    def _progress(self, fraction: float, text: str) -> None:
        self.progress.setValue(int(fraction * 1000))
        self.progress.setFormat(f"{text} %p%")

    def _failed(self, exc: Exception) -> None:
        self.progress.hide()
        self.check_button.setEnabled(True)
        message = exc.message if isinstance(exc, UniprogError) else str(exc)
        self.status.setText(texts.TOOLS_FAILED.format(message=message))
        QMessageBox.warning(self, texts.TOOLS_TITLE, message)
