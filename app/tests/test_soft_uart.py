"""Software UART on synchronous bitbang (ADR 0016 U-2, TS-14)."""

from typing import Any, ClassVar

import pytest

from test_ftdi_board import ENTRY
from uniprog.core import uart
from uniprog.core.device import DeviceService
from uniprog.core.events import DeviceState, UartData, UartLoopback, UartState
from uniprog.errors import DeviceError
from uniprog.hw import ftdi_board, pins
from uniprog.hw.sim import SimBoard, SimProvider
from uniprog.hw.uart import soft

from test_device import Recorder

# --- frames -----------------------------------------------------------------------------


def rx_samples(data: bytes, oversample: int = soft.OVERSAMPLE, idle: int = 20) -> bytes:
    """Samples as read back: RX carries the frames, idle stretches around them."""
    frames = soft.Encoder(oversample, tx=soft.RX).encode(data)
    rest = bytes([soft.IDLE | soft.RX]) * idle
    return rest + frames + rest


def test_frame_layout() -> None:
    assert soft.frame_bits(0x55) == [0, 1, 0, 1, 0, 1, 0, 1, 0, 1]
    samples = soft.Encoder(4).encode(b"\x01")
    assert len(samples) == 40
    levels = [1 if s & soft.TX else 0 for s in samples[::4]]
    assert levels == [0, 1, 0, 0, 0, 0, 0, 0, 0, 1]
    # ADBUS4-7 stay fixed in every sample: DIO_DIR = 1, J1P3_DIR = RST10_DIR = I2C_EN = 0.
    assert {s & 0xF0 for s in samples} == {pins.DIO_DIR}
    assert soft.OUTPUTS & soft.RX == 0 and soft.OUTPUTS & pins.MP_TDI == 0


def test_decoder_round_trip_any_chunking() -> None:
    data = uart.pattern()
    samples = rx_samples(data)
    for size in (1, 7, 80, 384, len(samples)):
        decoder = soft.Decoder()
        out = b"".join(decoder.feed(samples[i : i + size]) for i in range(0, len(samples), size))
        assert out == data, size
        assert decoder.framing_errors == 0


def test_decoder_tolerates_clock_offset() -> None:
    # Target 3 % slow: every 33rd sample doubled (8x oversampling keeps mid-bit reads valid).
    samples = rx_samples(b"Uniprog\x00\xff")
    stretched = bytearray()
    for i, value in enumerate(samples):
        stretched.append(value)
        if i % 33 == 0:
            stretched.append(value)
    assert soft.Decoder().feed(bytes(stretched)) == b"Uniprog\x00\xff"


def test_decoder_framing_error_and_noise() -> None:
    n = soft.OVERSAMPLE
    high, low = bytes([soft.RX]), b"\x00"
    broken = high * 10 + low * (10 * n) + high * 20  # stop bit low: framing error
    glitch = high * 10 + low * 2 + high * (12 * n)  # too short for a start bit
    decoder = soft.Decoder()
    assert decoder.feed(broken) == b""
    assert decoder.framing_errors == 1
    assert decoder.feed(glitch) == b""
    assert decoder.noise == 1


# --- port over the simulated stream -------------------------------------------------------


def test_sim_loopback_and_target_data() -> None:
    board = SimBoard()
    board.set_input(pins.VREF_OK, True)
    board.uart_loopback = True
    port = board.open_soft_uart(57_600)
    try:
        assert port.baudrate == 57_600
        assert board.soft_uart is not None and board.soft_uart.rate == 57_600 * 8
        port.write(b"hello")
        assert port.read(5, 2.0) == b"hello"
        board.uart_loopback = False
        board.soft_uart.feed(b"OK\r\n")
        assert port.read(4, 2.0) == b"OK\r\n"
        assert port.framing_errors == 0
        assert port.read(1, 0.05) == b""
    finally:
        port.close()
    assert board.soft_uart is None and not board.is_open


def test_sim_loopback_results_show_the_limit() -> None:
    board = SimBoard()
    board.set_input(pins.VREF_OK, True)
    board.uart_loopback = True
    board.soft_uart_max_baud = 115_200
    port = board.open_soft_uart(9600)
    try:
        results = uart.run_loopback(port, uart.SOFT_LOOPBACK_BAUDS)
    finally:
        port.close()
    assert [r.ok for r in results] == [b <= 115_200 for b in uart.SOFT_LOOPBACK_BAUDS]
    assert port.throughput > 0


def test_pump_error_reaches_the_caller() -> None:
    board = SimBoard()
    port = board.open_soft_uart(9600)
    board.lost = True
    with pytest.raises(DeviceError):
        for _ in range(200):
            port.read(1, 0.01)
    board.lost = False
    port.close()


def test_baud_limits() -> None:
    assert uart.baud_refusal(115_200, True) == ""
    assert "R59" in uart.baud_refusal(230_400, True)
    assert uart.baud_refusal(3_000_000, False) == ""
    assert uart.baud_refusal(0, False)


# --- device service ---------------------------------------------------------------------------


@pytest.fixture
def base_service():  # type: ignore[no-untyped-def]
    board = SimBoard()
    provider = SimProvider(board)
    recorder = Recorder()
    svc = DeviceService(provider, recorder, poll_interval_s=0.02)
    svc.start()
    recorder.wait(lambda: svc.state is DeviceState.IDLE)
    yield svc, board, recorder
    svc.stop()


def test_service_software_session(base_service) -> None:  # type: ignore[no-untyped-def]
    svc, board, recorder = base_service
    board.set_input(pins.VREF_OK, True)
    board.uart_loopback = True
    svc.open_uart(230_400, software=True)
    recorder.wait(lambda: bool(recorder.of(UartState)))
    refused = recorder.of(UartState)[-1]
    assert isinstance(refused, UartState) and not refused.open and "115200" in refused.message
    svc.open_uart(57_600, software=True)
    recorder.wait(lambda: any(isinstance(e, UartState) and e.open for e in recorder.events))
    opened = next(e for e in recorder.of(UartState) if isinstance(e, UartState) and e.open)
    assert isinstance(opened, UartState) and opened.software and opened.baudrate == 57_600
    svc.uart_write(b"ping")
    recorder.wait(lambda: b"ping" in b"".join(e.data for e in recorder.of(UartData)))  # type: ignore[attr-defined]
    svc.uart_loopback()
    recorder.wait(lambda: bool(recorder.of(UartLoopback)), timeout=20)
    results = recorder.of(UartLoopback)[0].results  # type: ignore[attr-defined]
    assert [r.requested for r in results] == list(uart.SOFT_LOOPBACK_BAUDS)
    svc.close_uart()
    recorder.wait(lambda: svc.state is DeviceState.IDLE and not svc.uart_open)
    assert board.lines.value & pins.CONTROL_OUT == pins.DEFAULT


# --- pyftdi stream ------------------------------------------------------------------------------


class FakeSyncFtdi:
    """Synchronous bitbang: each written byte comes back with RX following TX."""

    instances: ClassVar[list["FakeSyncFtdi"]] = []

    class BitMode:
        RESET = 0
        SYNCBB = 4

    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []
        self.fifo = bytearray()
        self.is_connected = False
        FakeSyncFtdi.instances.append(self)

    def open_from_url(self, url: str) -> None:
        self.is_connected = True

    def set_latency_timer(self, latency: int) -> None:
        self.calls.append(("latency", latency))

    def set_bitmode(self, mask: int, mode: int) -> None:
        self.calls.append(("bitmode", (mask, mode)))

    def purge_buffers(self) -> None:
        self.fifo.clear()

    def set_baudrate(self, baudrate: int, constrain: bool = True) -> int:
        self.calls.append(("baudrate", (baudrate, constrain)))
        return baudrate

    def write_data(self, data: bytes) -> int:
        if not self.calls or self.calls[-1][0] != "write":
            self.calls.append(("write", bytes(data[:1])))
        for value in data:
            self.fifo.append(value | soft.RX if value & soft.TX else value & ~soft.RX)
        return len(data)

    def read_data_bytes(self, size: int, attempt: int = 1) -> bytearray:
        data = self.fifo[:size]
        del self.fifo[:size]
        return data

    def close(self) -> None:
        self.is_connected = False
        self.calls.append(("close", None))


def test_ftdi_stream_opens_without_a_glitch(monkeypatch: pytest.MonkeyPatch) -> None:
    import pyftdi.ftdi

    FakeSyncFtdi.instances.clear()
    monkeypatch.setattr(pyftdi.ftdi, "Ftdi", FakeSyncFtdi)
    port = ftdi_board.FtdiBoard(ENTRY).open_soft_uart(9600)
    try:
        port.write(b"Z")
        assert port.read(1, 2.0) == b"Z"
    finally:
        port.close()
    calls = FakeSyncFtdi.instances[0].calls
    names = [c[0] for c in calls]
    # All inputs, idle sample into the latch, then the outputs; RESET before closing.
    assert calls[names.index("bitmode")] == ("bitmode", (0, FakeSyncFtdi.BitMode.SYNCBB))
    assert calls[names.index("write")] == ("write", bytes([soft.IDLE]))
    assert ("bitmode", (soft.OUTPUTS, FakeSyncFtdi.BitMode.SYNCBB)) in calls
    assert names.index("write") < calls.index(("bitmode", (soft.OUTPUTS, 4)))
    assert ("baudrate", (9600 * 8, False)) in calls
    assert calls[-2:] == [("bitmode", (0, FakeSyncFtdi.BitMode.RESET)), ("close", None)]
