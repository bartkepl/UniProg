"""Board variant (R59 detection) and UART session (ADR 0015, ADR 0016; TS-13, TS-15)."""

from pathlib import Path
from typing import Any, ClassVar

import pytest

from test_bringup import make_window
from test_ftdi_board import ENTRY
from uniprog.core import uart
from uniprog.core.device import DeviceService
from uniprog.core.events import DeviceState, UartData, UartLoopback, UartState, VariantDetected
from uniprog.errors import DeviceError
from uniprog.hw import ftdi_board, pins, variant
from uniprog.hw.sim import SimBoard, SimProvider
from uniprog.hw.variant import Detection, Variant
from uniprog.storage import settings

from test_device import Recorder

# --- detection --------------------------------------------------------------------------


def detect_on(board: SimBoard) -> Detection:
    session = board.open_gpio()
    try:
        return variant.detect(session.control)
    finally:
        session.close()


def test_detection_on_simulated_boards() -> None:
    board = SimBoard()
    assert detect_on(board) is Detection.BASE
    board.r59 = True
    assert detect_on(board) is Detection.R59
    board.set_input(pins.VREF_OK, True)
    assert detect_on(board) is Detection.NOT_POSSIBLE


def test_detection_leaves_the_default_state() -> None:
    board = SimBoard()
    board.r59 = True
    session = board.open_gpio()
    variant.detect(session.control)
    assert board.lines.value & pins.CONTROL_OUT == pins.DEFAULT
    assert board.lines.outputs == pins.CONTROL_OUT
    assert not board.lines.value & pins.MP_TDI
    session.close()


def test_classify_and_effective_variant() -> None:
    assert variant.classify([0, 1, 0]) is Detection.R59
    assert variant.classify([1, 1, 1]) is Detection.BASE
    assert variant.classify([0, 0, 0]) is Detection.AMBIGUOUS
    assert variant.effective(Variant.AUTO, Detection.R59) is Variant.R59
    assert variant.effective(Variant.AUTO, Detection.AMBIGUOUS) is None
    assert variant.effective(Variant.BASE, Detection.R59) is Variant.BASE
    assert variant.mismatch(Variant.BASE, Detection.R59)
    assert not variant.mismatch(Variant.AUTO, Detection.R59)
    assert not variant.mismatch(Variant.R59, None)


def test_programmer_settings_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "settings.toml"
    s = settings.Settings()
    s.programmer("UP000001").update(variant="r59", detected="r59", detected_at="2026-12-03")
    settings.save(s, path)
    again = settings.load(path)
    assert again.programmers["UP000001"]["variant"] == "r59"


# --- loopback logic ------------------------------------------------------------------------


class EchoPort:
    """Echo with a byte lost above ``limit`` bit/s."""

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.baudrate = 115_200
        self.buffer = b""

    def set_baudrate(self, baudrate: int) -> int:
        self.baudrate = baudrate
        return baudrate

    def write(self, data: bytes) -> None:
        self.buffer = data if self.baudrate <= self.limit else data[:-1]

    def read(self, size: int, timeout_s: float) -> bytes:
        data, self.buffer = self.buffer[:size], self.buffer[size:]
        return data

    def purge(self) -> None:
        self.buffer = b""


def test_loopback_reports_each_baud_rate() -> None:
    port = EchoPort(limit=1_000_000)
    results = uart.run_loopback(port)
    assert [r.ok for r in results] == [b <= 1_000_000 for b in uart.LOOPBACK_BAUDS]
    assert port.baudrate == 115_200  # restored
    assert "BŁĄD" in uart.summary(results)
    assert len(set(uart.pattern())) == 256


# --- device service ---------------------------------------------------------------------------


@pytest.fixture
def r59_service():  # type: ignore[no-untyped-def]
    board = SimBoard()
    board.r59 = True
    provider = SimProvider(board)
    recorder = Recorder()
    svc = DeviceService(provider, recorder, poll_interval_s=0.02)
    svc.start()
    recorder.wait(lambda: svc.state is DeviceState.IDLE)
    yield svc, board, recorder
    svc.stop()


def test_detection_on_open(r59_service) -> None:  # type: ignore[no-untyped-def]
    _svc, _board, recorder = r59_service
    recorder.wait(lambda: bool(recorder.of(VariantDetected)))
    event = recorder.of(VariantDetected)[0]
    assert isinstance(event, VariantDetected) and event.detection is Detection.R59


def test_uart_requires_vref(r59_service) -> None:  # type: ignore[no-untyped-def]
    svc, _board, recorder = r59_service
    svc.open_uart(115_200)
    recorder.wait(lambda: bool(recorder.of(UartState)))
    state = recorder.of(UartState)[-1]
    assert isinstance(state, UartState) and not state.open and "VREF" in state.message
    assert svc.state is DeviceState.IDLE and not svc.busy


def test_uart_session_loopback_and_close(r59_service) -> None:  # type: ignore[no-untyped-def]
    svc, board, recorder = r59_service
    board.set_input(pins.VREF_OK, True)
    board.uart_loopback = True
    board.uart_max_baud = 2_000_000
    svc.open_uart(115_200)
    recorder.wait(lambda: any(isinstance(e, UartState) and e.open for e in recorder.events))
    assert svc.uart_open and svc.busy and svc.state is DeviceState.BUSY_INTERNAL
    svc.uart_write(b"hello")
    recorder.wait(lambda: b"hello" in b"".join(e.data for e in recorder.of(UartData)))  # type: ignore[attr-defined]
    svc.uart_loopback()
    recorder.wait(lambda: bool(recorder.of(UartLoopback)))
    results = recorder.of(UartLoopback)[0].results  # type: ignore[attr-defined]
    assert [r.ok for r in results] == [b <= 2_000_000 for b in uart.LOOPBACK_BAUDS]
    svc.close_uart()
    recorder.wait(lambda: svc.state is DeviceState.IDLE and not svc.uart_open)
    assert not svc.busy
    assert board.lines.value & pins.CONTROL_OUT == pins.DEFAULT


def test_uart_device_loss(r59_service) -> None:  # type: ignore[no-untyped-def]
    svc, board, recorder = r59_service
    board.set_input(pins.VREF_OK, True)
    svc.open_uart(9600)
    recorder.wait(lambda: svc.uart_open)
    board.lost = True
    recorder.wait(lambda: svc.state is DeviceState.NONE)
    assert not svc.uart_open and not svc.busy


# --- pyftdi UART session ------------------------------------------------------------------------


class FakeFtdi:
    instances: ClassVar[list["FakeFtdi"]] = []

    class BitMode:
        RESET = 0

    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []
        self.baudrate = 0
        self.rx = bytearray(b"abc")
        FakeFtdi.instances.append(self)

    def open_from_url(self, url: str) -> None:
        self.calls.append(("open", url))

    def set_bitmode(self, mask: int, mode: int) -> None:
        self.calls.append(("bitmode", mode))

    def set_latency_timer(self, latency: int) -> None:
        self.calls.append(("latency", latency))

    def set_line_property(self, bits: int, stop: int, parity: str) -> None:
        self.calls.append(("line", (bits, stop, parity)))

    def set_flowctrl(self, flow: str) -> None:
        self.calls.append(("flow", flow))

    def set_dtr_rts(self, dtr: bool, rts: bool) -> None:
        self.calls.append(("dtr_rts", (dtr, rts)))

    def set_baudrate(self, baudrate: int, constrain: bool = True) -> int:
        if baudrate > 12_000_000:
            raise ValueError("baudrate")
        self.baudrate = baudrate
        return baudrate

    def purge_buffers(self) -> None:
        self.calls.append(("purge", None))

    def write_data(self, data: bytes) -> int:
        self.calls.append(("write", bytes(data)))
        return len(data)

    def read_data_bytes(self, size: int, attempt: int = 1) -> bytearray:
        data = self.rx[:size]
        del self.rx[:size]
        return data

    def close(self) -> None:
        self.calls.append(("close", None))


@pytest.fixture
def fake_ftdi(monkeypatch: pytest.MonkeyPatch) -> None:
    import pyftdi.ftdi

    FakeFtdi.instances.clear()
    monkeypatch.setattr(pyftdi.ftdi, "Ftdi", FakeFtdi)


def test_ftdi_uart_configuration(fake_ftdi) -> None:  # type: ignore[no-untyped-def]
    port = ftdi_board.FtdiBoard(ENTRY).open_uart(115_200)
    calls = dict(FakeFtdi.instances[0].calls)
    assert calls["bitmode"] == FakeFtdi.BitMode.RESET
    assert calls["line"] == (8, 1, "N") and calls["flow"] == ""
    assert calls["dtr_rts"] == (False, False)  # DTR# = DIO_DIR and RTS# stay high
    assert port.baudrate == 115_200
    port.write(b"x")
    assert port.read(3, 0.05) == b"abc"
    assert port.read(1, 0.01) == b""
    with pytest.raises(DeviceError):
        port.set_baudrate(20_000_000)
    port.close()


# --- GUI ----------------------------------------------------------------------------------------


def test_variant_dialog_and_device_bar(qtbot) -> None:  # type: ignore[no-untyped-def]
    board = SimBoard()
    board.r59 = True
    win = make_window(qtbot, SimProvider(board))
    qtbot.waitUntil(lambda: "detected" in win.settings.programmers.get(board.serial, {}))
    assert win.variant_label.text() == "R59"
    dialog = win.open_variant()
    assert dialog is not None
    dialog.choice.setCurrentIndex(dialog.choice.findData("base"))
    dialog.accept()
    assert win.settings.programmers[board.serial]["variant"] == "base"
    assert win.variant_label.text() == "bez R59"
    assert "wariant płytki: ustawienie: base" in win.diagnostic_report()
    win.shutdown()


def test_uart_dialog_loopback(qtbot) -> None:  # type: ignore[no-untyped-def]
    board = SimBoard()
    board.r59 = True
    board.uart_loopback = True
    win = make_window(qtbot, SimProvider(board))
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE)
    win.set_sim_input(pins.VREF_OK, True)
    qtbot.waitUntil(lambda: win.lines is not None and bool(win.lines & pins.VREF_OK))
    dialog = win.open_uart()
    assert dialog is not None
    dialog.open_button.click()
    qtbot.waitUntil(lambda: dialog.is_open, timeout=5000)
    dialog.input.setText("AT")
    dialog.send()
    qtbot.waitUntil(lambda: bytes(dialog.received) == b"AT\r\n", timeout=5000)
    dialog.loopback_button.click()
    qtbot.waitUntil(lambda: bool(dialog.loopback_results), timeout=5000)
    assert all(r.ok for r in dialog.loopback_results)
    assert "pętli zwrotnej" in dialog.status.text()
    dialog.close()
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    assert "OK" in win.diagnostic_report().split("Test pętli zwrotnej UART ==")[1]
    win.shutdown()


def test_uart_without_r59_uses_the_software_transport(qtbot) -> None:  # type: ignore[no-untyped-def]
    board = SimBoard()
    board.uart_loopback = True
    win = make_window(qtbot, SimProvider(board))
    qtbot.waitUntil(lambda: "detected" in win.settings.programmers.get("UP000000", {}))
    win.set_sim_input(pins.VREF_OK, True)
    qtbot.waitUntil(lambda: win.lines is not None and bool(win.lines & pins.VREF_OK))
    dialog = win.open_uart()
    assert dialog is not None
    assert "R59" in dialog.warning.text()
    assert dialog.software.isChecked() and not dialog.software.isEnabled()
    dialog.baud.setCurrentText("57600")
    dialog.open_button.click()
    qtbot.waitUntil(lambda: dialog.is_open, timeout=5000)
    assert "programowy" in dialog.status.text()
    dialog.input.setText("AT")
    dialog.send()
    qtbot.waitUntil(lambda: bytes(dialog.received) == b"AT\r\n", timeout=5000)
    dialog.close()
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    assert board.lines.value & pins.CONTROL_OUT == pins.DEFAULT
    win.shutdown()
