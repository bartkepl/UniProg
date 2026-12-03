"""Simulated programmer (doc/app/testy.md, chapter 2).

Used by tests and by the demonstration mode (``--sim``). The input lines ``VREF_OK``
and ``I2C_VCC_OK`` are set from outside; every GPIO write is recorded so tests can
check the order of mode transitions (doc/app/sprzet.md, chapter 3). The memory
models answer only when the control lines route the bus to them, like the real
board (mux, I2C buffer, memory supply).
"""

import threading
import time
from dataclasses import dataclass, field
from typing import Protocol

from uniprog.errors import DeviceError, NackError
from uniprog.hw import ft_eeprom, pins
from uniprog.hw.board import DeviceInfo
from uniprog.hw.sim_memories import Sim24Cxx, SimIce40, SimSpiNor
from uniprog.hw.uart import FORMAT_8N1, LineFormat, soft

SIM_SERIAL = "UP000000"

I2C_SESSION_MASK = 0xFFF8
"""Control lines available in an I2C session (ADBUS0-2 belong to the bus)."""
SPI_SESSION_MASK = 0xFFF0
"""Control lines available in an SPI session (ADBUS0-3 belong to the bus)."""


class SimUartTarget(Protocol):
    """Target on the UART lines (TX -> its RX, its TX -> RX), reset on pin 10 and AUX on
    pin 7 of the 10-pin connector."""

    line: LineFormat
    """Frame format the target uses; bytes in another format do not reach it."""

    def receive(self, data: bytes) -> bytes:
        """Bytes from the programmer; returns the answer."""
        ...

    def pins(self, reset: bool, aux: bool | None) -> None:
        """``reset``: pin 10 held low; ``aux``: level driven on pin 7, None when not driven."""
        ...


@dataclass
class SimLines:
    """Board state shared by the simulated board and its sessions."""

    value: int = 0
    inputs: int = 0
    """VREF_OK / I2C_VCC_OK levels set by the test or the demo menu."""
    history: list[tuple[int, int]] = field(default_factory=list)
    """(value, mask) of every write in order."""
    outputs: int = pins.CONTROL_OUT
    """Lines driven by the FT232H in the open GPIO session."""


class SimControlPort:
    def __init__(self, board: "SimBoard", mask: int = 0xFFFF) -> None:
        self._board = board
        self._mask = mask
        self.outputs = pins.CONTROL_OUT

    def read(self) -> int:
        self._board.check_alive()
        return self._board.read_lines() & self._mask

    def write(self, value: int, mask: int) -> None:
        self._board.check_alive()
        mask &= self._mask
        lines = self._board.lines
        lines.value = (lines.value & ~mask) | (value & mask)
        lines.history.append((value & mask, mask))
        self._board.lines_written()

    def set_outputs(self, outputs: int) -> None:
        """GPIO session only: output set of the board test (``pins.TEST_OUTPUTS``)."""
        self._board.check_alive()
        self.outputs = outputs
        self._board.lines.outputs = outputs


class SimSession:
    def __init__(self, board: "SimBoard", mask: int = 0xFFFF) -> None:
        self._board = board
        self.control = SimControlPort(board, mask)
        self.closed = False

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            self._board.session_closed()


class SimI2cBus:
    def __init__(self, board: "SimBoard") -> None:
        self._board = board

    def _device(self, address: int) -> Sim24Cxx | None:
        self._board.check_alive()
        if not self._board.i2c_routed():
            return None
        return next((d for d in self._board.i2c_devices if d.handles(address)), None)

    def probe(self, address: int) -> bool:
        device = self._device(address)
        return device is not None and not device.busy()

    def write(self, address: int, data: bytes) -> None:
        device = self._device(address)
        wp_low = bool(self._board.lines.value & pins.I2C_WP_LO)
        if device is None or not device.write(address, data, wp_low):
            raise NackError(f"Brak potwierdzenia (NACK) od adresu 0x{address:02X}.")

    def write_read(self, address: int, data: bytes, length: int) -> bytes:
        self.write(address, data)
        device = self._device(address)
        assert device is not None
        return device.read(length)


class SimSpiBus:
    def __init__(self, board: "SimBoard") -> None:
        self._board = board
        self.frequency = 6e6

    def exchange(
        self, out: bytes, read_length: int = 0, start: bool = True, stop: bool = True
    ) -> bytes:
        self._board.check_alive()
        board = self._board
        board.spi_selected = True
        try:
            if board.ice40 is not None and board.spi_routed():
                board.ice40.frame(bytes(out), stop)
                return b"\xff" * read_length
        finally:
            if stop:
                board.spi_selected = False
        device = self._board.spi_device
        if device is None or not self._board.spi_routed():
            return b"\xff" * read_length
        return device.exchange(bytes(out), read_length)

    def set_frequency(self, hz: float) -> float:
        self.frequency = hz
        return hz


class SimUart:
    """UART session: with R59 and a loopback jumper (TC2030 pin 6 - pin 4) the
    transmitted bytes come back; without R59 nothing reaches RXD (ADR 0015)."""

    def __init__(self, board: "SimBoard", baudrate: int, line: LineFormat = FORMAT_8N1) -> None:
        self._board = board
        self._baudrate = baudrate
        self.line = line
        self._rx = bytearray()
        self.written = bytearray()
        self.closed = False

    @property
    def baudrate(self) -> int:
        return self._baudrate

    def set_baudrate(self, baudrate: int) -> int:
        self._board.check_alive()
        self._baudrate = baudrate
        return baudrate

    def write(self, data: bytes) -> None:
        self._board.check_alive()
        self.written += data
        board = self._board
        vref = bool(board.lines.inputs & pins.VREF_OK)
        if board.r59 and board.uart_loopback and vref and self._baudrate <= board.uart_max_baud:
            self._rx += data
        answer = board.target_receive(data, self.line, vref)
        if answer and board.r59:
            self._rx += answer

    def feed(self, data: bytes) -> None:
        """Bytes sent by a simulated target."""
        self._rx += data

    def read(self, size: int, timeout_s: float) -> bytes:
        self._board.check_alive()
        data = bytes(self._rx[:size])
        del self._rx[:size]
        return data

    def purge(self) -> None:
        self._rx.clear()

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            self._board.uart = None
            self._board.session_closed()


class SimSampleIo:
    """Synchronous bitbang stream of the software UART. RX (``MP_TDO``) follows TX
    (``MP_TCK``) with the loopback jumper and VREF present (R59 not needed); samples of
    a simulated target (``feed``) override it; otherwise RX stays high (idle). Above
    ``soft_uart_max_baud`` the samples are lost (gaps of a too slow host). Idle chunks take
    real time, so the pump does not spin."""

    def __init__(self, board: "SimBoard", line: LineFormat = FORMAT_8N1) -> None:
        self._board = board
        self.line = line
        self._pending: list[bytes] = []
        self._target = bytearray()
        self._encoder = soft.Encoder(tx=soft.RX, line=line)
        self._tx_decoder = soft.Decoder(rx=soft.TX, line=line)
        self.rate = 0
        self.closed = False

    def set_rate(self, samples_per_s: int) -> int:
        self._board.check_alive()
        self.rate = samples_per_s
        return samples_per_s

    def write(self, samples: bytes) -> None:
        self._board.check_alive()
        self._pending.append(samples)

    def feed(self, data: bytes) -> None:
        """Bytes sent by a simulated target (8N1 at the current rate)."""
        self._target += self._encoder.encode(data)

    def read(self, size: int) -> bytes:
        self._board.check_alive()
        samples = self._pending.pop(0)
        board = self._board
        vref = bool(board.lines.inputs & pins.VREF_OK)
        if board.uart_target is not None:
            answer = board.target_receive(self._tx_decoder.feed(samples), self.line, vref)
            if answer:
                self._target += self._encoder.encode(answer)
        fast = self.rate > board.soft_uart_max_baud * soft.OVERSAMPLE
        tx_idle = all(v & soft.TX for v in samples)
        out = bytearray()
        for i, value in enumerate(samples):
            rx = 1
            if i < len(self._target):
                rx = 1 if self._target[i] & soft.RX else 0
            elif board.uart_loopback and vref:
                rx = 1 if value & soft.TX else 0
            if fast and i % 7 == 3:
                rx ^= 1
            out.append((value & ~soft.RX & 0xFF) | (soft.RX if rx else 0))
        injected = min(len(self._target), size)
        del self._target[:injected]
        if tx_idle and not injected and self.rate:
            time.sleep(max(size / self.rate, 0.002))
        return bytes(out)

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            self._board.soft_uart = None
            self._board.session_closed()


class SimBoard:
    def __init__(self, serial: str = SIM_SERIAL) -> None:
        self.serial = serial
        self.lines = SimLines(value=pins.resistor_default())
        self.lost = False
        self.i2c_devices: list[Sim24Cxx] = []
        self.spi_device: SimSpiNor | None = None
        self.ice40: SimIce40 | None = None
        """iCE40 on the 10-pin connector (SRAM load, WF-43); CDONE on AUX."""
        self.spi_selected = False
        self.i2c_short = False
        """Fault injection: J4.8 shorted, the programmer supply does not rise (BL-4)."""
        self.eeprom = ft_eeprom.build_image(serial)
        self.eeprom_write_error = False
        """Fault injection: the checksum word is not written (verification fails)."""
        self.r59 = False
        """R59 fitted (ADR 0015): MP_TDO follows MP_TDI without VREF, UART receives."""
        self.uart_loopback = False
        """Jumper TC2030 pin 6 (TX) - pin 4 (RX) for the loopback test."""
        self.uart_max_baud = 3_000_000
        self.uart: SimUart | None = None
        self.soft_uart_max_baud = 230_400
        """Fault injection limit: faster software UART loses samples (TS-14)."""
        self.soft_uart: SimSampleIo | None = None
        self.uart_target: SimUartTarget | None = None
        """Simulated target on the UART lines (STM32 bootloader, ...)."""
        self._lock = threading.Lock()
        self._open_sessions = 0

    # --- sessions ---------------------------------------------------------------

    def _open(self, mask: int) -> SimSession:
        self.check_alive()
        with self._lock:
            if self._open_sessions:
                raise DeviceError("Programator jest już otwarty.", self.serial)
            self._open_sessions += 1
        return SimSession(self, mask)

    def open_gpio(self) -> SimSession:
        return self._open(0xFFFF)

    def open_i2c(self, frequency_hz: float) -> tuple[SimSession, SimI2cBus]:
        return self._open(I2C_SESSION_MASK), SimI2cBus(self)

    def open_spi(self, frequency_hz: float) -> tuple[SimSession, SimSpiBus]:
        bus = SimSpiBus(self)
        bus.set_frequency(frequency_hz)
        return self._open(SPI_SESSION_MASK), bus

    def open_uart(self, baudrate: int, line: LineFormat = FORMAT_8N1) -> SimUart:
        self._open(0)
        self.uart = SimUart(self, baudrate, line)
        return self.uart

    def open_soft_uart(self, baudrate: int, line: LineFormat = FORMAT_8N1) -> soft.SoftUart:
        def factory() -> SimSampleIo:
            self._open(0)
            self.soft_uart = SimSampleIo(self, line)
            return self.soft_uart

        return soft.open_with(factory, baudrate, self.serial, line)

    def target_receive(self, data: bytes, line: LineFormat, vref: bool) -> bytes:
        target = self.uart_target
        if target is None or not data or not vref or line != target.line:
            return b""
        return target.receive(data)

    def read_eeprom(self) -> bytes:
        self.check_alive()
        return bytes(self.eeprom)

    def write_eeprom(self, image: bytes) -> None:
        self.check_alive()
        if len(image) != ft_eeprom.SIZE:
            raise DeviceError("Nieprawidłowy rozmiar obrazu EEPROM.", self.serial)
        data = bytearray(image)
        if self.eeprom_write_error:
            data[0xFE:0x100] = self.eeprom[0xFE:0x100]
        self.eeprom = bytes(data)

    def session_closed(self) -> None:
        with self._lock:
            self._open_sessions = max(0, self._open_sessions - 1)
        # Without a session the FT232H returns to UART mode: resistors define the lines.
        self.lines.value = pins.resistor_default()
        self.lines.outputs = pins.CONTROL_OUT
        self.lines_written()

    @property
    def is_open(self) -> bool:
        return self._open_sessions > 0

    def check_alive(self) -> None:
        if self.lost:
            raise DeviceError("Utracono połączenie z programatorem.", self.serial)

    # --- lines ------------------------------------------------------------------

    def lines_written(self) -> None:
        if self.uart_target is not None:
            value = self.lines.value
            aux = bool(value & pins.AUX_DATA) if value & pins.AUX_DIR else None
            self.uart_target.pins(bool(value & pins.RST10_DIR), aux)
        if self.ice40 is not None:
            reset = bool(self.lines.value & pins.RST10_DIR)
            self.ice40.creset(reset, self.spi_selected)

    def set_input(self, mask: int, present: bool) -> None:
        if present:
            self.lines.inputs |= mask
        else:
            self.lines.inputs &= ~mask

    def read_lines(self) -> int:
        inputs = self.lines.inputs
        if self.lines.value & pins.I2C_PWR_EN and not self.i2c_short:
            inputs |= pins.I2C_VCC_OK  # programmer supplies the memory (Q1)
        mask = pins.VREF_OK | pins.I2C_VCC_OK
        value = (self.lines.value & ~mask) | (inputs & mask)
        if self.ice40 is not None and not value & pins.AUX_DIR:
            # U11 towards the programmer: AUX_DATA shows CDONE.
            value = (value & ~pins.AUX_DATA) | (pins.AUX_DATA if self.ice40.cdone else 0)
        if not inputs & pins.VREF_OK and not value & pins.MODE_SWD:
            # U8 in Hi-Z: MP_TDO is pulled up, or follows MP_TDI through R59 (variant.py)
            tdi_driven = bool(self.lines.outputs & pins.MP_TDI)
            follows = self.r59 and tdi_driven and not value & pins.MP_TDI
            value = (value & ~pins.MP_TDO) | (0 if follows else pins.MP_TDO)
        return value

    def i2c_routed(self) -> bool:
        lines = self.read_lines()
        needed = pins.MODE_SWD | pins.I2C_EN | pins.I2C_VCC_OK
        return lines & needed == needed

    def spi_routed(self) -> bool:
        lines = self.read_lines()
        return not lines & pins.MODE_SWD and bool(lines & pins.VREF_OK)


class SimProvider:
    """Provides one simulated programmer with demo memories attached."""

    def __init__(self, board: SimBoard | None = None, demo_memories: bool = True) -> None:
        self.board = board or SimBoard()
        self.connected = True
        self.driver_ok = True
        """False: the device is seen with another driver (ADR 0011)."""
        self.configured = True
        """False: FT232H with an empty EEPROM (0403:6014)."""
        if demo_memories and board is None:
            self.board.i2c_devices.append(Sim24Cxx(256, 8, 1, 0))
            self.board.spi_device = SimSpiNor()

    def scan(self) -> list[DeviceInfo]:
        if not self.connected or self.board.lost:
            return []
        if not self.configured:
            return [
                DeviceInfo(
                    self.board.serial,
                    "FT232H",
                    False,
                    self.driver_ok,
                    pins.FTDI_VID,
                    pins.FT232H_PID,
                )
            ]
        return [DeviceInfo(self.board.serial, pins.PRODUCT_DESCRIPTION, True, self.driver_ok)]

    def open(self, serial: str) -> SimBoard:
        if serial != self.board.serial or not self.connected:
            raise DeviceError("Nie znaleziono programatora.", serial)
        return self.board
