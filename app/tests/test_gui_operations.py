"""Operations and Log tabs on the simulated programmer (WF-20, WF-30, WF-60, WF-61, WN-03)."""

from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox

from uniprog.core.events import DeviceState
from uniprog.gui.main_window import MainWindow
from uniprog.hw import pins
from uniprog.hw.sim import SimProvider
from uniprog.storage import presets
from uniprog.storage.settings import Settings
from uniprog.targets import loader
from uniprog.targets.model import Preset

PROFILES, _ = loader.load_builtin()


@pytest.fixture
def window(qtbot):  # type: ignore[no-untyped-def]
    provider = SimProvider()
    win = MainWindow(PROFILES, Settings(), simulated=True, provider=provider)
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    yield win, provider
    win.shutdown()


def set_vref(qtbot, win: MainWindow, present: bool) -> None:  # type: ignore[no-untyped-def]
    win.set_sim_input(pins.VREF_OK, present)
    qtbot.waitUntil(lambda: win.lines is not None and bool(win.lines & pins.VREF_OK) == present)


def run(qtbot, win: MainWindow, operation: str, **values) -> None:  # type: ignore[no-untyped-def]
    page = win.operations_page
    page.apply_values(values)
    request = page.build_request(operation, values.get("output"))
    assert win.run_operation(request)
    qtbot.waitUntil(lambda: not win.busy, timeout=15000)


def test_buttons_blocked_without_vref(qtbot, window) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    win.target_panel.select("stm32-swd", family_id="f4", connector_id="tc2050")
    page = win.operations_page
    assert not page.buttons["identify"].isEnabled()
    assert "VREF" in page.buttons["identify"].toolTip()
    set_vref(qtbot, win, True)
    assert page.buttons["identify"].isEnabled()
    assert "VREF" in win.vref_label.text() and "wykryte" in win.vref_label.text()


def test_identify_runs_and_logs(qtbot, window) -> None:  # type: ignore[no-untyped-def]
    win, provider = window
    win.target_panel.select("stm32-swd", family_id="f4", connector_id="tc2050")
    set_vref(qtbot, win, True)
    run(qtbot, win, "identify")
    assert "zakończono pomyślnie" in win.statusBar().currentMessage()
    assert "DPIDR" in win.log_page.visible_text()
    assert provider.board.is_open  # reopened after the tool
    assert provider.board.lines.value & pins.CONTROL_OUT == pins.DEFAULT


def test_failed_operation_switches_to_log(qtbot, window, monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    monkeypatch.setenv("UNIPROG_FAKE_SCENARIO", "verify-fail")
    win.target_panel.select("stm32-swd", family_id="f4", connector_id="tc2050")
    set_vref(qtbot, win, True)
    image = tmp_path / "app.hex"
    image.write_text(":00000001FF\n")
    run(qtbot, win, "program", file=str(image))
    assert "błąd" in win.statusBar().currentMessage()
    assert win.tabs.currentWidget() is win.log_page


def test_locked_target_is_not_ok(qtbot, window, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    monkeypatch.setenv("UNIPROG_FAKE_SCENARIO", "locked")
    win.target_panel.select("cortex-m-swd", family_id="nrf52", connector_id="tc2030")
    set_vref(qtbot, win, True)
    run(qtbot, win, "identify")
    assert "błąd" in win.statusBar().currentMessage()
    assert "APPROTECT" in win.log_page.visible_text()


def test_cancel_running_operation(qtbot, window, monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    monkeypatch.setenv("UNIPROG_FAKE_SCENARIO", "slow")
    win.target_panel.select("gowin-gw1n", family_id="gw1n-9c", connector_id="tc2050")
    set_vref(qtbot, win, True)
    bitstream = tmp_path / "top.fs"
    bitstream.write_bytes(b"\0")
    page = win.operations_page
    page.apply_values({"file": str(bitstream)})
    assert win.run_operation(page.build_request("program-flash"))
    qtbot.waitUntil(lambda: win.busy and win.device_state is DeviceState.RELEASED, timeout=5000)
    win.cancel_operation()
    qtbot.waitUntil(lambda: not win.busy, timeout=10000)
    assert "przerwano" in win.statusBar().currentMessage()
    assert win.device_state is DeviceState.IDLE


def test_destructive_operation_asks(qtbot, window, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    win.target_panel.select("stm32-swd", family_id="f4", connector_id="tc2050")
    asked: list[str] = []

    def answer(*args, **kwargs):  # type: ignore[no-untyped-def]
        asked.append(args[2])
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", answer)
    assert not win.operations_page.confirm("rdp-unlock")
    assert "KASUJE CAŁY FLASH" in asked[0]


def test_pin3_warning_once_per_session(qtbot, window, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    win.target_panel.select("stm32-swd", family_id="f4", connector_id="tc2030")
    shown: list[str] = []

    def warn(*args, **kwargs):  # type: ignore[no-untyped-def]
        shown.append(args[2])
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "warning", warn)
    assert win.operations_page.confirm("identify")
    assert win.operations_page.confirm("identify")
    assert len(shown) == 1 and "pin 3" in shown[0]


def test_unsupported_operation_disabled(qtbot, window) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    set_vref(qtbot, win, True)
    win.target_panel.select("stm32-swd", family_id="l0", connector_id="tc2050")
    assert not win.operations_page.buttons["option-bytes"].isEnabled()
    assert win.operations_page.buttons["rdp-unlock"].isEnabled()


def test_preset_keeps_operation_fields(qtbot, window, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    win.target_panel.select("stm32-swd", family_id="g4", connector_id="tc2050")
    image = tmp_path / "proj" / "build" / "app.bin"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"\0")
    win.operations_page.apply_values(
        {"file": str(image), "address": "0x08004000", "speed_khz": 2000}
    )
    win.preset = Preset(name="P")
    path = tmp_path / "proj" / "p.uniprog.toml"
    assert win.save_preset(path)
    saved = presets.load(path)
    assert saved.files["file"] == "build/app.bin"
    assert saved.options["address"] == "0x08004000" and saved.options["speed_khz"] == 2000
    win.operations_page.apply_values({"file": "", "address": "", "speed_khz": 100})
    assert win.open_preset(path)
    values = win.operations_page.values()
    assert Path(values["file"]) == image.resolve() and values["speed_khz"] == 2000


def test_shutdown_returns_to_default(qtbot, window) -> None:  # type: ignore[no-untyped-def]
    win, provider = window
    win.shutdown()
    assert not provider.board.is_open
    assert provider.board.lines.value == pins.resistor_default()


def test_tools_summary_in_simulation(qtbot, window) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    summary = win.tools_summary()
    assert "OpenOCD: 0.12.0 (symulacja)" in summary and "openFPGALoader: 1.1.1" in summary


def test_target_cfg_row_only_for_user_family(qtbot, window) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    form = win.operations_page.form
    win.target_panel.select("stm32-swd", family_id="f4", connector_id="tc2050")
    assert not form.isRowVisible(win.operations_page.cfg_row)
    win.target_panel.select("jtag-device", connector_id="tc2050")
    assert form.isRowVisible(win.operations_page.cfg_row)
