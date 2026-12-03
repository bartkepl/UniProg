"""Bring-up functions on the simulator: EEPROM read, board test, driver hints, report."""

import json
from pathlib import Path

import pytest
from PySide6.QtCore import Qt

from uniprog.core import board_test
from uniprog.core.board_test import StepResult, Verdict
from uniprog.core.device import DeviceService
from uniprog.core.events import BoardTestState, DeviceState, EepromRead
from uniprog.core.interlocks import Requirements
from uniprog.core.jobs import Job
from uniprog.gui.dialogs.board_test_dialog import parse_volts
from uniprog.gui.main_window import MainWindow
from uniprog.hw import pins
from uniprog.hw.sim import SimProvider
from uniprog.storage.settings import Settings
from uniprog.targets import loader

from test_device import FnStep, Recorder, run_job

PROFILES, _ = loader.load_builtin()


@pytest.fixture
def service():  # type: ignore[no-untyped-def]
    provider = SimProvider()
    recorder = Recorder()
    svc = DeviceService(provider, recorder, poll_interval_s=0.02)
    svc.start()
    recorder.wait(lambda: svc.state is DeviceState.IDLE)
    yield svc, provider, recorder
    svc.stop()


# --- device service -------------------------------------------------------------------


def test_eeprom_read_event(service) -> None:  # type: ignore[no-untyped-def]
    svc, provider, recorder = service
    svc.read_eeprom()
    recorder.wait(lambda: bool(recorder.of(EepromRead)))
    [event] = recorder.of(EepromRead)
    assert event.data == provider.board.eeprom and event.serial == provider.board.serial


def test_test_state_is_applied_and_restored(service) -> None:  # type: ignore[no-untyped-def]
    svc, provider, recorder = service
    value = pins.DEFAULT | pins.MP_TCK | pins.LED_ACT
    svc.apply_test_state(value, pins.TEST_OUTPUTS)
    recorder.wait(lambda: bool(recorder.of(BoardTestState)))
    assert recorder.of(BoardTestState)[-1].ok
    assert svc.testing
    assert provider.board.lines.value & pins.LED_ACT
    svc.end_test()
    recorder.wait(lambda: not svc.testing and provider.board.lines.value == pins.DEFAULT)


def test_test_state_respects_interlocks(service) -> None:  # type: ignore[no-untyped-def]
    svc, provider, recorder = service
    provider.board.set_input(pins.I2C_VCC_OK, True)  # target supplies J4.8 (BL-3)
    svc.apply_test_state(pins.DEFAULT | pins.I2C_PWR_EN)
    recorder.wait(lambda: bool(recorder.of(BoardTestState)))
    refused = recorder.of(BoardTestState)[-1]
    assert not refused.ok and "J4.8" in refused.message
    assert not provider.board.lines.value & pins.I2C_PWR_EN
    provider.board.set_input(pins.VREF_OK, True)  # Tag-Connect attached (BL-2)
    svc.apply_test_state(pins.DEFAULT | pins.I2C_EN)
    recorder.wait(lambda: len(recorder.of(BoardTestState)) == 2)
    assert not recorder.of(BoardTestState)[-1].ok


def test_jobs_are_refused_during_the_board_test(service) -> None:  # type: ignore[no-untyped-def]
    svc, _provider, recorder = service
    svc.apply_test_state(pins.DEFAULT | pins.LED_ACT)
    recorder.wait(lambda: svc.testing)
    finished = run_job(svc, recorder, Job("x", [FnStep(lambda ctx: None)], Requirements()))
    assert not finished.ok and "test płytki" in finished.message
    svc.end_test()
    recorder.wait(lambda: not svc.testing)
    assert run_job(svc, recorder, Job("y", [FnStep(lambda ctx: None)], Requirements())).ok


# --- board test model -------------------------------------------------------------------


def test_steps_are_consistent() -> None:
    ids = [s.id for s in board_test.STEPS]
    assert len(ids) == len(set(ids))
    for step in board_test.STEPS:
        assert step.outputs & ~pins.TEST_OUTPUTS == 0
        assert step.value & ~0xFFFF == 0
        assert step.measurements or step.inputs or step.confirm or step.expect_refused
        measurement_ids = [m.id for m in step.measurements]
        assert len(measurement_ids) == len(set(measurement_ids))
    assert sum(len(s.measurements) for s in board_test.STEPS) > 30


def test_evaluate() -> None:
    step = next(s for s in board_test.STEPS if s.id == "A10")
    result = StepResult("A10")
    assert board_test.evaluate(step, result) is Verdict.PENDING
    result.measured["J4.8"] = 3.02
    result.confirmed = True
    result.inputs = {"VREF_OK": 0, "I2C_VCC_OK": 1}
    assert board_test.evaluate(step, result) is Verdict.OK
    result.measured["J4.8"] = 2.1
    assert board_test.evaluate(step, result) is Verdict.FAIL
    refused = next(s for s in board_test.STEPS if s.expect_refused)
    assert board_test.evaluate(refused, StepResult(refused.id, refused=False)) is Verdict.FAIL
    skipped = StepResult(step.id, skipped=True)
    assert board_test.evaluate(step, skipped) is Verdict.SKIPPED


def test_save_and_report(tmp_path: Path) -> None:
    results = {"A2": StepResult("A2", confirmed=True, inputs={"VREF_OK": 0, "I2C_VCC_OK": 0})}
    path = board_test.save(tmp_path, "USB 1:7", results)
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["serial"] == "USB 1:7" and len(payload["steps"]) == len(board_test.STEPS)
    assert next(s for s in payload["steps"] if s["step_id"] == "A2")["verdict"] == "OK"
    text = board_test.report_text("UP000001", results)
    assert "A2" in text and "Podsumowanie" in text


def test_parse_volts() -> None:
    assert parse_volts("3,29") == pytest.approx(3.29)
    assert parse_volts(" 0.5 V") == pytest.approx(0.5)
    assert parse_volts("") is None
    with pytest.raises(ValueError):
        parse_volts("abc")


# --- GUI ------------------------------------------------------------------------------


def make_window(qtbot, provider: SimProvider) -> MainWindow:  # type: ignore[no-untyped-def]
    win = MainWindow(PROFILES, Settings(), simulated=True, provider=provider)
    qtbot.addWidget(win)
    return win


def test_eeprom_is_read_and_checked_after_connecting(qtbot) -> None:  # type: ignore[no-untyped-def]
    provider = SimProvider()
    image = bytearray(provider.board.eeprom)
    image[0x00] = 0x10  # VCP driver: wrong
    provider.board.eeprom = bytes(image)
    win = make_window(qtbot, provider)
    qtbot.waitUntil(lambda: provider.board.serial in win.eeprom_images, timeout=5000)
    assert "Port A Driver" in win.statusBar().currentMessage()
    dialog = win.open_eeprom()
    assert dialog is not None
    qtbot.waitUntil(lambda: dialog.table.rowCount() > 5, timeout=5000)
    marks = [dialog.table.item(r, 4).text() for r in range(dialog.table.rowCount())]
    assert "✗" in marks
    dialog.close()
    win.shutdown()


def test_board_test_dialog_flow(qtbot, isolated_home: Path) -> None:  # type: ignore[no-untyped-def]
    provider = SimProvider()
    win = make_window(qtbot, provider)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    dialog = win.open_board_test()
    assert dialog is not None
    step = board_test.STEPS[1]  # A2: LED ACT
    dialog.step_list.setCurrentRow(1)
    qtbot.waitUntil(lambda: bool(provider.board.lines.value & pins.LED_ACT), timeout=5000)
    # all inputs as expected -> no tags in the text; separators must still render as spaces
    assert dialog.inputs_label.textFormat() is Qt.TextFormat.RichText
    dialog.confirm.setCurrentIndex(1)
    dialog.accept_step()
    assert board_test.evaluate(step, dialog.results[step.id]) is Verdict.OK
    assert dialog.step_list.currentRow() == 2  # moved on
    dialog.accept()
    qtbot.waitUntil(lambda: win.device is not None and not win.device.testing, timeout=5000)
    qtbot.waitUntil(lambda: provider.board.lines.value == pins.DEFAULT, timeout=5000)
    assert "A2" in win.last_board_test
    assert list((isolated_home / "logs").glob("board-test-*.json"))
    # reopening and closing without results must not overwrite the previous run
    again = win.open_board_test()
    assert again is not None and again.report_button.isVisibleTo(again)
    again.accept()
    qtbot.waitUntil(lambda: win.test_dialog is None, timeout=5000)
    assert "A2     OK" in win.last_board_test
    assert len(list((isolated_home / "logs").glob("board-test-*.json"))) == 1
    win.shutdown()


def test_driver_and_configuration_hints(qtbot, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    provider = SimProvider()
    provider.driver_ok = False
    win = make_window(qtbot, provider)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.DRIVER_ERROR, timeout=5000)
    assert "WinUSB" in win.statusBar().currentMessage()
    dialog = win.show_driver_help()
    assert "WinUSB" in dialog.state.text() and dialog.install_button.isEnabled()
    assert dialog.install()
    qtbot.waitUntil(lambda: dialog.install_result is not None, timeout=5000)
    assert dialog.install_result is not None and dialog.install_result.ok
    dialog.close()
    provider.configured = False
    win.device.refresh()
    qtbot.waitUntil(lambda: "0403:6014" in win.statusBar().currentMessage(), timeout=5000)
    dialog = win.show_driver_help()
    assert "FT_PROG" in dialog.state.text() and not dialog.install_button.isEnabled()
    dialog.close()
    win.shutdown()


def test_diagnostic_report_file(qtbot, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    provider = SimProvider()
    win = make_window(qtbot, provider)
    qtbot.waitUntil(lambda: provider.board.serial in win.eeprom_images, timeout=5000)
    path = tmp_path / "raport.txt"
    win.save_report(path)
    text = path.read_text(encoding="utf-8")
    assert "Raport diagnostyczny Uniprog" in text
    assert "OK  VID / PID" in text and "tryb: symulacja" in text
    win.shutdown()
