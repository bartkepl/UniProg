"""Dialogs "Narzędzia" and "O programie" (WF-90, WF-93)."""

from pathlib import Path

import pytest

from uniprog.gui.dialogs.about_dialog import AboutDialog
from uniprog.gui.dialogs.tools_dialog import ToolsDialog
from uniprog.storage.settings import Settings
from uniprog.tools import locate

from test_manager import openocd_http


def test_tools_dialog_check_and_install(
    qtbot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(locate, "probe_version", lambda spec, command: (0, 12, 0))
    monkeypatch.setenv("PATH", str(tmp_path))
    settings = Settings()
    dialog = ToolsDialog(settings, http=openocd_http())
    qtbot.addWidget(dialog)
    assert dialog.table.item(0, 1).text() == "nie znaleziono"
    dialog.check_latest()
    qtbot.waitUntil(lambda: dialog.check_button.isEnabled(), timeout=5000)
    assert dialog.table.item(0, 2).text() == "0.12.0-7"
    dialog.install("openocd")
    qtbot.waitUntil(lambda: "Zainstalowano" in dialog.status.text(), timeout=5000)
    assert dialog.table.item(0, 1).text() == "0.12.0"
    assert "menedżer" in dialog.table.item(0, 3).text()


def test_tools_dialog_one_source_failing(
    qtbot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(locate, "probe_version", lambda spec, command: (0, 12, 0))
    monkeypatch.setenv("PATH", str(tmp_path))
    http = openocd_http()
    http.routes = {u: d for u, d in http.routes.items() if "UniProg" not in u}
    dialog = ToolsDialog(Settings(), http=http)
    qtbot.addWidget(dialog)
    dialog.check_latest()
    qtbot.waitUntil(lambda: dialog.check_button.isEnabled(), timeout=5000)
    assert dialog.table.item(0, 2).text() == "0.12.0-7"
    assert "openFPGALoader" in dialog.status.text()


def test_tools_dialog_user_path(qtbot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(locate, "probe_version", lambda spec, command: (0, 12, 0))
    monkeypatch.setenv("PATH", str(tmp_path))
    exe = tmp_path / "openocd.exe"
    exe.write_bytes(b"")
    settings = Settings()
    dialog = ToolsDialog(settings)
    qtbot.addWidget(dialog)
    dialog.set_user_path("openocd", exe)
    assert settings.tool_paths["openocd"] == str(exe)
    assert "wskazany" in dialog.table.item(0, 3).text()
    dialog.clear_user_path("openocd")
    assert "openocd" not in settings.tool_paths


def test_about_dialog_shows_licences(qtbot) -> None:  # type: ignore[no-untyped-def]
    dialog = AboutDialog("OpenOCD: nie znaleziono")
    qtbot.addWidget(dialog)
    titles = [dialog.table.item(r, 0).text() for r in range(dialog.table.rowCount())]
    assert any("PySide6" in t for t in titles)
    dialog.show_text("LGPL-3.0.txt")
    assert "LESSER GENERAL PUBLIC LICENSE" in dialog.text.toPlainText()
