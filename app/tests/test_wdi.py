"""WinUSB installation with wdi-simple (ADR 0011, ADR 0018)."""

from pathlib import Path

import pytest

from uniprog.hw.board import DeviceInfo
from uniprog.tools import wdi


def fake_exe(tmp_path: Path) -> Path:
    exe = tmp_path / "wdi-simple.exe"
    exe.write_bytes(b"MZ")
    return exe


def test_find_uses_the_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    exe = fake_exe(tmp_path)
    monkeypatch.setenv(wdi.ENV_OVERRIDE, str(exe))
    assert wdi.find() == exe


def test_arguments_target_the_uniprog_pair_only(tmp_path: Path) -> None:
    args = wdi.arguments(tmp_path)
    assert args[args.index("--vid") + 1] == "0x1209"
    assert args[args.index("--pid") + 1] == "0x0001"
    assert args[args.index("--type") + 1] == "0"  # WinUSB
    line = wdi.command_line(
        Path("C:/Program Files/Uniprog/bin/wdi-simple.exe"), args, tmp_path / "l.log"
    )
    assert line.startswith('/s /c ""C:') and line.endswith('2>&1"')


def test_exit_codes() -> None:
    assert wdi.signed(0) == 0
    assert wdi.signed(0xFFFFFFF1) == -15
    assert "administratora" in wdi.describe(-15)
    assert "zainstalowany" in wdi.describe(0)
    assert "(-42)" in wdi.describe(-42)


def test_install_success_reads_the_log(tmp_path: Path) -> None:
    calls: list[tuple[str, str]] = []

    def runner(program: str, parameters: str, timeout_s: float) -> int:
        calls.append((program, parameters))
        log = Path(parameters.split('> "')[1].split('"')[0])
        log.write_text("Extracting driver files...\nSuccess\n", "utf-8")
        return 0

    result = wdi.install(fake_exe(tmp_path), runner)
    assert result.ok and result.code == 0 and "Success" in result.log
    assert calls[0][0] == "cmd.exe" and "--vid 0x1209" in calls[0][1]


def test_install_errors(tmp_path: Path) -> None:
    exe = fake_exe(tmp_path)
    failed = wdi.install(exe, lambda p, a, t: 0xFFFFFFED)  # -19 unsigned driver
    assert not failed.ok and failed.code == -19 and "niepodpisany" in failed.message

    def cancelled(program: str, parameters: str, timeout_s: float) -> int:
        error = OSError("cancelled")
        error.winerror = wdi.UAC_CANCELLED  # type: ignore[attr-defined]
        raise error

    assert "anulowana" in wdi.install(exe, cancelled).message

    def slow(program: str, parameters: str, timeout_s: float) -> int:
        raise TimeoutError

    assert "zbyt długo" in wdi.install(exe, slow).message


def test_install_without_wdi(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(wdi, "find", lambda: None)
    result = wdi.install()
    assert not result.ok and result.code is None


def test_dialog_without_wdi_shows_zadig(qtbot) -> None:  # type: ignore[no-untyped-def]
    from uniprog.gui.dialogs.driver_dialog import DriverDialog

    info = DeviceInfo("UP000001", "Uniprog", True, False)
    dialog = DriverDialog(info, None, lambda r: None)
    qtbot.addWidget(dialog)
    assert not dialog.install_button.isEnabled()
    assert "Zadig" in dialog.status.text()
    assert not dialog.install()


def test_dialog_reports_failure(qtbot) -> None:  # type: ignore[no-untyped-def]
    from uniprog.gui.dialogs.driver_dialog import DriverDialog

    results: list[wdi.InstallResult] = []
    failure = wdi.InstallResult(False, -15, wdi.describe(-15), "log text")
    dialog = DriverDialog(None, lambda: failure, results.append)
    qtbot.addWidget(dialog)
    assert dialog.install()
    qtbot.waitUntil(lambda: bool(results), timeout=5000)
    assert "administratora" in dialog.status.text()
    assert dialog.log.toPlainText() == "log text"
    assert dialog.install_button.isEnabled()
