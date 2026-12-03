"""Serial (production) mode, WF-80."""

import json
from pathlib import Path

import pytest

from test_gui_operations import set_vref
from uniprog.core import serial
from uniprog.core.events import DeviceState
from uniprog.core.serial import Phase, SerialRunner, SerialStep
from uniprog.gui.main_window import MainWindow
from uniprog.hw.sim import SimProvider
from uniprog.storage.settings import Settings
from uniprog.targets import loader

PROFILES, _ = loader.load_builtin()


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def make_runner(tmp_path: Path, accept: bool = True) -> tuple[SerialRunner, Clock, list[str]]:
    clock = Clock()
    started: list[str] = []

    def step(name: str) -> SerialStep:
        return SerialStep(name, lambda: started.append(name) is None and accept)

    runner = SerialRunner(
        [step("erase"), step("program")],
        lambda r: None,
        tmp_path / "serial.jsonl",
        {"profile": "stm32-swd"},
        clock=clock,
    )
    return runner, clock, started


def attach(runner: SerialRunner, clock: Clock, vref: bool) -> None:
    runner.lines(vref)
    clock.advance(serial.SETTLE_S)
    runner.tick()


def test_cycle_counts_and_logs(tmp_path: Path) -> None:
    runner, clock, started = make_runner(tmp_path)
    runner.start(vref=False)
    assert runner.phase is Phase.WAIT_TARGET
    runner.lines(True)  # bounce: not stable yet
    runner.lines(False)
    clock.advance(serial.SETTLE_S)
    runner.tick()
    assert runner.phase is Phase.WAIT_TARGET and not started
    attach(runner, clock, True)
    assert runner.phase is Phase.RUNNING and started == ["erase"]
    runner.job_finished(True)
    assert started == ["erase", "program"] and runner.index == 1
    clock.advance(2.0)
    runner.job_finished(True)
    assert runner.phase is Phase.WAIT_REMOVAL and runner.stats.ok == 1
    clock.advance(5.0)
    runner.tick()
    assert runner.phase is Phase.WAIT_REMOVAL  # still attached
    attach(runner, clock, False)
    assert runner.phase is Phase.WAIT_TARGET
    attach(runner, clock, True)
    runner.job_finished(False, "verify failed")
    assert runner.stats.failed == 1 and "erase: verify failed" in runner.message
    assert started.count("program") == 1  # sequence stops at the failed operation
    entries = [json.loads(line) for line in (tmp_path / "serial.jsonl").read_text().splitlines()]
    assert [e["result"] for e in entries] == ["ok", "error"]
    assert entries[0]["board"] == 1 and entries[0]["profile"] == "stm32-swd"
    assert entries[0]["duration_s"] == 2.0


def test_board_attached_at_start_is_skipped(tmp_path: Path) -> None:
    runner, clock, started = make_runner(tmp_path)
    runner.start(vref=True)
    assert runner.phase is Phase.WAIT_REMOVAL
    clock.advance(10)
    runner.tick()
    assert not started


def test_refused_job_and_stop_after_board(tmp_path: Path) -> None:
    runner, clock, _ = make_runner(tmp_path, accept=False)
    runner.start(vref=False)
    attach(runner, clock, True)
    assert runner.stats.failed == 1 and "odrzucił" in runner.message
    runner2, clock2, _ = make_runner(tmp_path)
    runner2.start(vref=False)
    attach(runner2, clock2, True)
    runner2.stop()
    assert runner2.phase is Phase.RUNNING and runner2.stopping
    runner2.job_finished(True)
    runner2.job_finished(True)
    assert runner2.phase is Phase.STOPPED and runner2.stats.ok == 1


def test_empty_sequence_rejected() -> None:
    with pytest.raises(ValueError):
        SerialRunner([], lambda r: None)


# --- GUI ----------------------------------------------------------------------------------


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(serial, "serial_log_file", lambda: tmp_path / "serial.jsonl")
    provider = SimProvider()
    win = MainWindow(PROFILES, Settings(), simulated=True, provider=provider)
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    yield win
    win.shutdown()


def test_serial_dialog_two_boards(qtbot, window, tmp_path) -> None:  # type: ignore[no-untyped-def]
    win = window
    win.target_panel.select("stm32-swd", family_id="f4", connector_id="tc2050")
    dialog = win.open_serial()
    assert dialog is not None
    ids = [dialog.operations.item(i).text() for i in range(dialog.operations.count())]
    assert "Odczyt" not in " ".join(ids)
    dialog.select(["identify", "reset"])
    dialog.toggle()
    runner = win.serial_runner
    assert runner is not None and runner.phase is Phase.WAIT_TARGET
    assert "Podłącz" in dialog.state.text()
    for number in (1, 2):
        set_vref(qtbot, win, True)
        qtbot.waitUntil(lambda n=number: runner.stats.total == n, timeout=20000)
        assert runner.phase is Phase.WAIT_REMOVAL
        assert "OK" in dialog.state.text()
        set_vref(qtbot, win, False)
        qtbot.waitUntil(lambda: runner.phase is Phase.WAIT_TARGET, timeout=5000)
    assert runner.stats.ok == 2 and dialog.history.count() == 2
    assert "OK: 2" in dialog.counters.text()
    dialog.toggle()
    assert win.serial_runner is None and not dialog.running
    assert len((tmp_path / "serial.jsonl").read_text().splitlines()) == 2
    dialog.close()
