"""Software UART on FT232H synchronous bitbang (ADR 0016, variant 6, step U-2).

Every sample written to ADBUS0-7 returns one sample of the lines read in the same clock,
so a continuous stream of samples at ``OVERSAMPLE`` x baud rate both shapes TX and
samples RX:

- TX: ``MP_TCK`` (ADBUS0) -> U7 -> ``TGT_CLK`` (TC2030 pin 6, TC2050 pin 4),
- RX: ``TGT_TDO`` -> U8 -> ``TDO_A`` -> mux ch2 (``MODE_SWD = 0``, R22) -> R9 -> ``MP_TDO``
  (ADBUS2); works without R59.

ADBUS4-7 are part of every sample and stay fixed: ``DIO_DIR = 1`` (U7 towards the
target), ``J1P3_DIR = 0`` (U12 in Hi-Z on the target side: no echo on J1.3),
``RST10_DIR = 0``, ``I2C_EN = 0``. ``MP_TDI`` and ``MP_TMS`` are inputs as in the
hardware UART mode. ACBUS returns to the EEPROM function (TriSt-PU): resistors define
the lines (doc/uniprog.md, chapter 13).

A pump thread keeps ``DEPTH`` chunks in flight, so the FT232H FIFOs neither run empty
(a gap stretches the TX level and loses RX samples) nor fill up (synchronous bitbang
stops clocking). The reachable rate depends on the host: ``throughput`` reports the
share of real time covered by samples (TS-14).
"""

import logging
import threading
import time
from collections.abc import Callable
from typing import Protocol

from uniprog.errors import DeviceError
from uniprog.hw import pins
from uniprog.hw.uart import FORMAT_8N1, LineFormat

log = logging.getLogger(__name__)

OVERSAMPLE = 8
MAX_BAUD = 115_200
"""Highest baud rate offered for the software transport; estimate (ADR 0016) until the
TS-14 measurement replaces it."""
TX = pins.MP_TCK
RX = pins.MP_TDO
OUTPUTS = pins.MP_TCK | pins.DIO_DIR | pins.J1P3_DIR | pins.RST10_DIR | pins.I2C_EN
"""ADBUS lines driven in the session (low byte of the control word)."""
IDLE = pins.MP_TCK | pins.DIO_DIR
"""Sample at rest: TX high, U7 towards the target, U12 Hi-Z, reset and I2C off."""
CHUNK = 384
DEPTH = 2
"""Chunks in flight: DEPTH x CHUNK stays below the 1 KiB FIFOs of the FT232H."""
READ_POLL_S = 0.002


class SampleIo(Protocol):
    """Synchronous bitbang stream: each written sample yields one read sample."""

    def set_rate(self, samples_per_s: int) -> int:
        """Set the sample clock; returns the actual rate."""
        ...

    def write(self, samples: bytes) -> None: ...

    def read(self, size: int) -> bytes:
        """Exactly ``size`` samples (the ones produced by earlier writes)."""
        ...

    def close(self) -> None:
        """Leave bitbang: the FT232H returns to UART mode (resistors define the lines)."""
        ...


# --- frames -----------------------------------------------------------------------------


def frame_bits(byte: int, line: LineFormat = FORMAT_8N1) -> list[int]:
    """Start bit, 8 data bits LSB first, optional parity bit, stop bits."""
    parity = [line.parity_bit(byte)] if line.parity != "N" else []
    return [0, *((byte >> i) & 1 for i in range(8)), *parity, *([1] * line.stop_bits)]


def _frame_table(oversample: int, idle: int, tx: int, line: LineFormat) -> list[bytes]:
    high = bytes([idle | tx]) * oversample
    low = bytes([idle & ~tx & 0xFF]) * oversample
    return [b"".join(high if bit else low for bit in frame_bits(b, line)) for b in range(256)]


class Encoder:
    def __init__(
        self,
        oversample: int = OVERSAMPLE,
        idle: int = IDLE,
        tx: int = TX,
        line: LineFormat = FORMAT_8N1,
    ) -> None:
        self._table = _frame_table(oversample, idle, tx, line)

    def encode(self, data: bytes) -> bytes:
        return b"".join(self._table[b] for b in data)


class Decoder:
    """RX samples -> bytes. Start on a falling edge, each bit read in its middle; a frame
    whose start bit is no longer low at mid-bit is noise, a low stop bit counts as a
    framing error and a wrong parity bit as a parity error (the byte is dropped in both
    cases). State is kept across ``feed`` calls."""

    def __init__(
        self, oversample: int = OVERSAMPLE, rx: int = RX, line: LineFormat = FORMAT_8N1
    ) -> None:
        self.oversample = oversample
        self.line = line
        self._map = bytes(0x31 if v & rx else 0x30 for v in range(256))
        self._bits = b""
        """Undecoded tail as ASCII '0'/'1' (starts at the previous sample when idle)."""
        self.framing_errors = 0
        self.parity_errors = 0
        self.noise = 0

    def reset(self) -> None:
        self._bits = b""

    def feed(self, samples: bytes) -> bytes:
        bits = self._bits + samples.translate(self._map)
        n = self.oversample
        frame = self.line.bits * n
        parity = self.line.parity != "N"
        out = bytearray()
        pos = 0
        while True:
            edge = bits.find(b"10", pos)
            if edge < 0:
                pos = max(len(bits) - 1, 0)
                break
            start = edge + 1
            if start + frame - n // 2 >= len(bits):
                pos = edge
                break
            mid = start + n // 2
            if bits[mid] != 0x30:
                self.noise += 1
                pos = start
                continue
            value = 0
            for i in range(8):
                if bits[mid + (i + 1) * n] == 0x31:
                    value |= 1 << i
            stop = mid + (9 + parity) * n
            if bits[stop] != 0x31:
                self.framing_errors += 1
            elif parity and (bits[mid + 9 * n] == 0x31) != self.line.parity_bit(value):
                self.parity_errors += 1
            else:
                out.append(value)
            # Resume at the stop bit: the next edge cannot come earlier.
            pos = stop
        self._bits = bits[pos:]
        return bytes(out)


# --- port --------------------------------------------------------------------------------


class SoftUart:
    """``UartPort`` over a ``SampleIo`` stream (see the module description)."""

    transport = "software"

    def __init__(
        self,
        io: SampleIo,
        baudrate: int,
        serial: str = "",
        oversample: int = OVERSAMPLE,
        chunk: int = CHUNK,
        depth: int = DEPTH,
        line: LineFormat = FORMAT_8N1,
    ) -> None:
        self._io = io
        self.line = line
        self._serial = serial
        self._oversample = oversample
        self._chunk = chunk
        self._depth = depth
        self._encoder = Encoder(oversample, line=line)
        self._decoder = Decoder(oversample, line=line)
        self._idle = bytes([IDLE]) * chunk
        self._lock = threading.Lock()
        self._tx = bytearray()
        self._rx = bytearray()
        self._error: BaseException | None = None
        self._running = False
        self._thread: threading.Thread | None = None
        self._rate = 0
        self.samples = 0
        self.elapsed_s = 0.0
        self._start_pump(baudrate)

    # --- UartPort -------------------------------------------------------------------

    @property
    def baudrate(self) -> int:
        return self._rate // self._oversample

    def set_baudrate(self, baudrate: int) -> int:
        self._stop_pump()
        self._start_pump(baudrate)
        return self.baudrate

    def write(self, data: bytes) -> None:
        self._check()
        samples = self._encoder.encode(data)
        with self._lock:
            self._tx += samples

    def read(self, size: int, timeout_s: float) -> bytes:
        deadline = time.monotonic() + timeout_s
        while True:
            self._check()
            with self._lock:
                if len(self._rx) >= size or time.monotonic() >= deadline:
                    data = bytes(self._rx[:size])
                    del self._rx[:size]
                    return data
            time.sleep(READ_POLL_S)

    def purge(self) -> None:
        with self._lock:
            self._rx.clear()

    def close(self) -> None:
        self._stop_pump()
        if self.elapsed_s:
            log.info(
                "Software UART %s: %d samples, throughput %.2f, framing errors %d",
                self._serial,
                self.samples,
                self.throughput,
                self._decoder.framing_errors,
            )
        self._io.close()

    # --- diagnostics ------------------------------------------------------------------

    @property
    def throughput(self) -> float:
        """Samples per real second relative to the sample clock; below 1 means gaps."""
        if not self.elapsed_s or not self._rate:
            return 0.0
        return self.samples / (self.elapsed_s * self._rate)

    @property
    def framing_errors(self) -> int:
        return self._decoder.framing_errors

    @property
    def parity_errors(self) -> int:
        return self._decoder.parity_errors

    @property
    def tx_pending(self) -> int:
        """Samples still to be sent."""
        with self._lock:
            return len(self._tx)

    # --- pump -----------------------------------------------------------------------------

    def _check(self) -> None:
        if self._error is not None:
            error = self._error
            if isinstance(error, DeviceError):
                raise error
            raise DeviceError("Błąd transportu programowego UART.", f"{self._serial}: {error}")

    def _start_pump(self, baudrate: int) -> None:
        self._rate = self._io.set_rate(max(baudrate, 1) * self._oversample)
        self._decoder.reset()
        self._running = True
        self._thread = threading.Thread(target=self._pump, name="soft-uart", daemon=True)
        self._thread.start()

    def _stop_pump(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(2.0)
            self._thread = None

    def _next_chunk(self) -> bytes:
        with self._lock:
            take = min(len(self._tx), self._chunk)
            data = bytes(self._tx[:take])
            del self._tx[:take]
        # TX frames are queued whole, so padding with idle samples happens between frames.
        return data + self._idle[: self._chunk - take]

    def _pump(self) -> None:
        inflight: list[int] = []
        started = time.perf_counter()
        try:
            while self._running or inflight:
                while self._running and len(inflight) < self._depth:
                    chunk = self._next_chunk()
                    self._io.write(chunk)
                    inflight.append(len(chunk))
                if not inflight:
                    break
                samples = self._io.read(inflight.pop(0))
                received = self._decoder.feed(samples)
                self.samples += len(samples)
                if received:
                    with self._lock:
                        self._rx += received
        except BaseException as exc:  # reported to the caller by the next call
            self._error = exc
            log.warning("Software UART pump stopped: %s", exc)
        finally:
            self.elapsed_s += time.perf_counter() - started


def open_with(
    factory: Callable[[], SampleIo],
    baudrate: int,
    serial: str = "",
    line: LineFormat = FORMAT_8N1,
) -> SoftUart:
    """Open the stream and start the port; the stream is closed when the start fails."""
    io = factory()
    try:
        return SoftUart(io, baudrate, serial, line=line)
    except BaseException:
        io.close()
        raise
