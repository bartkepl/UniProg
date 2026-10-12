"""Dialog "O programie": version, author, licences of components, tool versions (WF-93)."""

from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from uniprog import __version__, licenses
from uniprog.gui import texts


class AboutDialog(QDialog):
    def __init__(self, tools_summary: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(texts.ACTION_ABOUT.replace("&", ""))
        tabs = QTabWidget()

        program = QLabel(texts.ABOUT_TEXT.format(version=__version__))
        program.setOpenExternalLinks(True)
        program.setWordWrap(True)
        tabs.addTab(program, texts.ABOUT_TAB_PROGRAM)

        components = QWidget()
        self.table = QTableWidget(len(licenses.DEPENDENCIES), 3)
        self.table.setHorizontalHeaderLabels(list(texts.ABOUT_COLUMNS))
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        for row, dep in enumerate(licenses.DEPENDENCIES):
            for column, value in enumerate((dep.title, dep.version, dep.license)):
                self.table.setItem(row, column, QTableWidgetItem(value))
        self.table.resizeColumnsToContents()
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        buttons = QHBoxLayout()
        for name in licenses.available_texts():
            button = QPushButton(name.removesuffix(".txt"))
            button.clicked.connect(lambda _=False, n=name: self.show_text(n))
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout = QVBoxLayout(components)
        layout.addWidget(self.table)
        layout.addLayout(buttons)
        layout.addWidget(self.text, 1)
        tabs.addTab(components, texts.ABOUT_TAB_COMPONENTS)

        tools = QLabel(tools_summary)
        tools.setWordWrap(True)
        tabs.addTab(tools, texts.ABOUT_TAB_TOOLS)

        close = QPushButton(texts.HEX_CLOSE)
        close.clicked.connect(self.accept)
        main = QVBoxLayout(self)
        main.addWidget(tabs)
        footer = QHBoxLayout()
        footer.addStretch(1)
        footer.addWidget(close)
        main.addLayout(footer)
        self.resize(760, 560)

    def show_text(self, name: str) -> None:
        self.text.setPlainText(licenses.text(name))
