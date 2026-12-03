"""pyftdi implementation of ``Board`` (doc/app/sprzet.md, chapter 4).

Sessions: GPIO (``GpioMpsseController``, 16 lines), I2C (``I2cController``, GPIO on
bits 3-15), SPI (``SpiController``, GPIO on bits 4-15) and UART (``Ftdi`` in UART mode,
ADR 0015). Each session opens the
MPSSE engine with the control lines already at the requested state (``initial``),
so opening never produces a glitch on DIR or enable lines. Closing returns the
FT232H to UART mode, where the external resistors define the lines (DEFAULT).

All pyftdi and USB exceptions are converted to ``DeviceError``.
"""

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import partial
from typing import Any

from uniprog.errors import DeviceError, NackError
from uniprog.hw import pins, usb
from uniprog.hw.board import DeviceInfo
from uniprog.hw.uart import FORMAT_8N1, LineFormat, soft

log = logging.getLogger(__name__)


EEPROM_SIZE = 256
"""93LC56B: 2 kbit (doc/uniprog.md, chapter 6)."""
GPIO_FREQUENCY_HZ = 1e6
I2C_GPIO = 0xFFF8
"""Control lines available in an I2C session (ADBUS0-2 belong to the bus)."""
SPI_GPIO = 0xFFF0
"""Control lines available in an SPI session (ADBUS0-3 belong to the bus)."""


def _device_errors() -> tuple[type[BaseException], ...]:
    import usb.core
    from pyftdi.ftdi import FtdiError
    from pyftdi.gpio import GpioException
    from pyftdi.i2c import I2cIOError
    from pyftdi.spi import SpiIOError
    from pyftdi.usbtools import UsbToolsError

    return (
        FtdiError,
        GpioException,
        I2cIOError,
        SpiIOError,
        UsbToolsError,
        usb.core.USBError,
        OSError,
        ValueError,
    )


@contextmanager
def _guard(action: str, serial: str) -> Iterator[None]:
    try:
        yield
    except DeviceError:
        raise
    except _device_errors() as exc:
        raise DeviceError(
            f"Błąd komunikacji z programatorem ({action}).", f"{serial}: {exc}"
        ) from exc


def _call[T](action: str, serial: str, function: Callable[[], T]) -> T:
    with _guard(action, serial):
        return function()


# --- GPIO session -----------------------------------------------------------------


class GpioControlPort:
    """Control word in the GPIO session; ``set_outputs`` is used by the board test."""

    def __init__(self, controller: Any, serial: str, value: int) -> None:
        self._gpio = controller
        self._serial = serial
        self._value = value
        self._outputs = pins.CONTROL_OUT

    @property
    def outputs(self) -> int:
        return self._outputs

    def read(self) -> int:
        def run() -> int:
            sample = self._gpio.read()
            return int(sample[0] if isinstance(sample, (tuple, list)) else sample)

        return _call("odczyt linii", self._serial, run)

    def write(self, value: int, mask: int) -> None:
        self._value = (self._value & ~mask) | (value & mask)
        out = self._value & self._outputs
        _call("zapis linii", self._serial, lambda: self._gpio.write(out))

    def set_outputs(self, outputs: int) -> None:
        """Change the output set (CONTROL_OUT ... TEST_OUTPUTS, CONTROL_OUT_AUX for the UART
        entry sequences); other lines become inputs."""
        allowed = pins.TEST_OUTPUTS | pins.AUX_DATA
        if outputs & ~allowed:
            raise ValueError(f"Lines 0x{outputs & ~allowed:04X} cannot be outputs")

        def run() -> None:
            self._gpio.set_direction(0xFFFF, outputs)
            self._outputs = outputs
            self._gpio.write(self._value & outputs)

        _call("kierunek linii", self._serial, run)


class GpioSession:
    def __init__(self, url: str, serial: str, initial: int) -> None:
        from pyftdi.gpio import GpioMpsseController

        self._serial = serial
        self._controller = GpioMpsseController()
        _call(
            "otwarcie sesji GPIO",
            serial,
            lambda: self._controller.configure(
                url, direction=pins.CONTROL_OUT, initial=initial, frequency=GPIO_FREQUENCY_HZ
            ),
        )
        self.control = GpioControlPort(self._controller, serial, initial)
        self.control.write(initial, pins.CONTROL_OUT)

    def read_eeprom(self) -> bytes:
        """EEPROM read uses control transfers, independent of the MPSSE mode."""
        ftdi = self._controller.ftdi
        return bytes(
            _call(
                "odczyt EEPROM", self._serial, lambda: ftdi.read_eeprom(0, EEPROM_SIZE, EEPROM_SIZE)
            )
        )

    def write_eeprom(self, image: bytes) -> None:
        """Whole-image write through control transfers (93C56, 128 words)."""
        ftdi = self._controller.ftdi
        _call("zapis EEPROM", self._serial, lambda: ftdi.overwrite_eeprom(image, dry_run=False))

    def close(self) -> None:
        with _guard("zamknięcie sesji", self._serial):
            self._controller.close()


# --- bus sessions -------------------------------------------------------------------


class BusControlPort:
    """Control lines through the GPIO port of an I2C or SPI controller."""

    def __init__(self, controller: Any, serial: str, available: int) -> None:
        self._bus = controller
        self._serial = serial
        self._available = available
        self._outputs = pins.CONTROL_OUT & available
        self._value = 0

    def read(self) -> int:
        value = _call("odczyt linii", self._serial, lambda: self._bus.read_gpio(with_output=True))
        return int(value) & self._available

    def write(self, value: int, mask: int) -> None:
        self._value = (self._value & ~mask) | (value & mask)
        out = self._value & self._outputs
        _call("zapis linii", self._serial, lambda: self._bus.write_gpio(out))


class BusSession:
    def __init__(self, controller: Any, serial: str, available: int) -> None:
        self._controller = controller
        self._serial = serial
        self.control = BusControlPort(controller, serial, available)
        # pyftdi keeps the low byte of the GPIO state for its bus commands only after
        # write_gpio: set it now, before the first transaction (DIO_DIR, J1P3_DIR).
        self.control.write(pins.DEFAULT, pins.CONTROL_OUT)

    def close(self) -> None:
        with _guard("zamknięcie sesji", self._serial):
            self._controller.close()


class FtdiI2cBus:
    def __init__(self, controller: Any, serial: str) -> None:
        self._i2c = controller
        self._serial = serial

    def _nack[T](self, address: int, action: Callable[[], T]) -> T:
        from pyftdi.i2c import I2cNackError

        try:
            return _call("I2C", self._serial, action)
        except DeviceError as exc:
            if isinstance(exc.__cause__, I2cNackError):
                raise NackError(f"Brak potwierdzenia (NACK) od adresu 0x{address:02X}.") from exc
            raise

    def write(self, address: int, data: bytes) -> None:
        self._nack(address, lambda: self._i2c.write(address, data))

    def write_read(self, address: int, data: bytes, length: int) -> bytes:
        return bytes(self._nack(address, lambda: self._i2c.exchange(address, data, length)))

    def probe(self, address: int) -> bool:
        return bool(_call("I2C", self._serial, lambda: self._i2c.poll(address)))


class FtdiSpiBus:
    def __init__(self, port: Any, serial: str) -> None:
        self._port = port
        self._serial = serial

    def exchange(
        self, out: bytes, read_length: int = 0, start: bool = True, stop: bool = True
    ) -> bytes:
        return bytes(
            _call(
                "SPI",
                self._serial,
                lambda: self._port.exchange(out, read_length, start=start, stop=stop),
            )
        )

    def set_frequency(self, hz: float) -> float:
        def run() -> float:
            self._port.set_frequency(hz)
            return float(self._port.frequency)

        return _call("SPI", self._serial, run)


# --- UART session (ADR 0015) ------------------------------------------------------------


UART_LATENCY_MS = 2
UART_READ_POLL_S = 0.002


class FtdiUart:
    """FT232H in UART mode on its own handle.

    DTR# (ADBUS4 = ``DIO_DIR``) and RTS# (ADBUS2, through R9 to ``TDO_A``) are set
    explicitly to the inactive level (pin high): ``DIO_DIR`` keeps its default state
    and RTS# matches the idle level of RX, so no current flows through R9 at rest."""

    def __init__(self, url: str, serial: str, baudrate: int, line: LineFormat = FORMAT_8N1) -> None:
        import time

        from pyftdi.ftdi import Ftdi

        self._time = time
        self._serial = serial
        self.line = line
        self._ftdi = Ftdi()

        def run() -> None:
            self._ftdi.open_from_url(url)
            self._ftdi.set_bitmode(0, Ftdi.BitMode.RESET)
            self._ftdi.set_latency_timer(UART_LATENCY_MS)
            self._ftdi.set_line_property(8, line.stop_bits, line.parity)
            self._ftdi.set_flowctrl("")
            self._ftdi.set_dtr_rts(False, False)
            self._ftdi.set_baudrate(baudrate, constrain=True)
            self._ftdi.purge_buffers()

        try:
            _call("otwarcie sesji UART", serial, run)
        except DeviceError:
            self.close()
            raise

    @property
    def baudrate(self) -> int:
        return int(self._ftdi.baudrate)

    def set_baudrate(self, baudrate: int) -> int:
        return int(_call("prędkość UART", self._serial, lambda: self._ftdi.set_baudrate(baudrate)))

    def write(self, data: bytes) -> None:
        _call("zapis UART", self._serial, lambda: self._ftdi.write_data(data))

    def read(self, size: int, timeout_s: float) -> bytes:
        received = bytearray()
        deadline = self._time.monotonic() + timeout_s
        while len(received) < size:
            chunk = self._read_chunk(size - len(received))
            received += chunk
            if len(received) >= size or self._time.monotonic() >= deadline:
                break
            if not chunk:
                self._time.sleep(UART_READ_POLL_S)
        return bytes(received)

    def _read_chunk(self, size: int) -> bytes:
        return bytes(
            _call("odczyt UART", self._serial, lambda: self._ftdi.read_data_bytes(size, attempt=1))
        )

    def purge(self) -> None:
        _call("UART", self._serial, self._ftdi.purge_buffers)

    def close(self) -> None:
        with _guard("zamknięcie sesji UART", self._serial):
            self._ftdi.close()


SOFT_LATENCY_MS = 1
SOFT_READ_TIMEOUT_S = 1.0


class FtdiSampleIo:
    """Synchronous bitbang stream for the software UART (``hw/uart/soft.py``).

    Opening without a glitch: all lines as inputs, the idle sample written to the output
    latch, only then the output set (``DIO_DIR`` keeps its default level throughout)."""

    def __init__(self, url: str, serial: str) -> None:
        from pyftdi.ftdi import Ftdi

        self._serial = serial
        self._ftdi = Ftdi()
        self.closed = False

        def run() -> None:
            self._ftdi.open_from_url(url)
            self._ftdi.set_latency_timer(SOFT_LATENCY_MS)
            self._ftdi.set_bitmode(0, Ftdi.BitMode.SYNCBB)
            self._ftdi.purge_buffers()
            self._ftdi.write_data(bytes([soft.IDLE]))
            self._ftdi.read_data_bytes(1, attempt=8)
            self._ftdi.set_bitmode(soft.OUTPUTS, Ftdi.BitMode.SYNCBB)
            self._ftdi.purge_buffers()

        try:
            _call("otwarcie transportu programowego UART", serial, run)
        except DeviceError:
            self.close()
            raise

    def set_rate(self, samples_per_s: int) -> int:
        return int(
            _call(
                "prędkość próbkowania",
                self._serial,
                lambda: self._ftdi.set_baudrate(samples_per_s, constrain=False),
            )
        )

    def write(self, samples: bytes) -> None:
        _call("zapis próbek", self._serial, lambda: self._ftdi.write_data(samples))

    def read(self, size: int) -> bytes:
        import time

        received = bytearray()
        deadline = time.monotonic() + SOFT_READ_TIMEOUT_S
        while len(received) < size:
            chunk = _call("odczyt próbek", self._serial, partial(self._chunk, size - len(received)))
            received += chunk
            if not chunk and time.monotonic() > deadline:
                raise DeviceError(
                    "Transport programowy UART: brak próbek z programatora.",
                    f"{self._serial}: {len(received)}/{size}",
                )
        return bytes(received)

    def _chunk(self, size: int) -> bytes:
        return bytes(self._ftdi.read_data_bytes(size, attempt=1))

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        from pyftdi.ftdi import Ftdi

        with _guard("zamknięcie transportu programowego UART", self._serial):
            try:
                if self._ftdi.is_connected:
                    self._ftdi.set_bitmode(0, Ftdi.BitMode.RESET)
            finally:
                self._ftdi.close()


# --- board and provider ---------------------------------------------------------------


class FtdiBoard:
    def __init__(self, entry: usb.UsbEntry) -> None:
        self._entry = entry
        self._gpio: GpioSession | None = None

    @property
    def serial(self) -> str:
        return self._entry.key

    @property
    def url(self) -> str:
        return self._entry.url

    def open_gpio(self) -> GpioSession:
        self._gpio = GpioSession(self.url, self.serial, pins.DEFAULT)
        return self._gpio

    def open_i2c(self, frequency_hz: float) -> tuple[BusSession, FtdiI2cBus]:
        from pyftdi.i2c import I2cController

        controller = I2cController()
        _call(
            "otwarcie sesji I2C",
            self.serial,
            lambda: controller.configure(
                self.url,
                frequency=frequency_hz,
                direction=pins.CONTROL_OUT & I2C_GPIO,
                initial=pins.DEFAULT & I2C_GPIO,
                clockstretching=False,
            ),
        )
        # configure() derives the GPIO pin set from ``initial``: declare all lines.
        _call(
            "kierunek linii",
            self.serial,
            lambda: controller.set_gpio_direction(I2C_GPIO, pins.CONTROL_OUT & I2C_GPIO),
        )
        return BusSession(controller, self.serial, I2C_GPIO), FtdiI2cBus(controller, self.serial)

    def open_spi(self, frequency_hz: float) -> tuple[BusSession, FtdiSpiBus]:
        from pyftdi.spi import SpiController

        controller = SpiController(cs_count=1)
        _call(
            "otwarcie sesji SPI",
            self.serial,
            lambda: controller.configure(
                self.url,
                frequency=frequency_hz,
                direction=pins.CONTROL_OUT & SPI_GPIO,
                initial=pins.DEFAULT & SPI_GPIO,
            ),
        )
        port = _call("SPI", self.serial, lambda: controller.get_port(0, frequency_hz, 0))
        return BusSession(controller, self.serial, SPI_GPIO), FtdiSpiBus(port, self.serial)

    def open_uart(self, baudrate: int, line: LineFormat = FORMAT_8N1) -> FtdiUart:
        return FtdiUart(self.url, self.serial, baudrate, line)

    def open_soft_uart(self, baudrate: int, line: LineFormat = FORMAT_8N1) -> soft.SoftUart:
        return soft.open_with(
            lambda: FtdiSampleIo(self.url, self.serial), baudrate, self.serial, line
        )

    def read_eeprom(self) -> bytes:
        """Read the configuration EEPROM; uses the open GPIO session or a short one."""
        if self._gpio is not None and self._gpio_open():
            return self._gpio.read_eeprom()
        session = self.open_gpio()
        try:
            return session.read_eeprom()
        finally:
            session.close()
            self._gpio = None

    def write_eeprom(self, image: bytes) -> None:
        if len(image) != EEPROM_SIZE:
            raise DeviceError("Nieprawidłowy rozmiar obrazu EEPROM.", self.serial)
        if self._gpio is not None and self._gpio_open():
            self._gpio.write_eeprom(image)
            return
        session = self.open_gpio()
        try:
            session.write_eeprom(image)
        finally:
            session.close()
            self._gpio = None

    def _gpio_open(self) -> bool:
        assert self._gpio is not None
        return bool(self._gpio._controller.is_connected)


class FtdiProvider:
    """Programmers on USB (Uniprog pair and FT232H with an empty EEPROM)."""

    def __init__(self) -> None:
        self._entries: dict[str, usb.UsbEntry] = {}
        self._open: dict[str, FtdiBoard] = {}

    def scan(self) -> list[DeviceInfo]:
        found = usb.enumerate_devices()
        result: list[DeviceInfo] = []
        entries: dict[str, usb.UsbEntry] = {}
        for entry in found:
            if not entry.driver_ok:
                # A device held open by this program cannot be probed again (WinUSB
                # allows one handle): keep the information from the last scan.
                previous = next(
                    (
                        e
                        for e in self._entries.values()
                        if (e.bus, e.address) == (entry.bus, entry.address) and e.key in self._open
                    ),
                    None,
                )
                if previous is not None:
                    entry = previous
            entries[entry.key] = entry
            result.append(
                DeviceInfo(
                    entry.key,
                    entry.product or texts_unknown(entry),
                    entry.configured,
                    entry.driver_ok,
                    vid=entry.vid,
                    pid=entry.pid,
                )
            )
        self._entries = entries
        self._open = {k: b for k, b in self._open.items() if k in entries}
        return result

    def open(self, serial: str) -> FtdiBoard:
        entry = self._entries.get(serial)
        if entry is None:
            raise DeviceError("Nie znaleziono programatora.", serial)
        usb.setup()
        from pyftdi.usbtools import UsbTools

        UsbTools.flush_cache()  # the device may have been re-plugged since the last open
        board = FtdiBoard(entry)
        self._open[serial] = board
        return board


def texts_unknown(entry: usb.UsbEntry) -> str:
    """Description when the strings cannot be read (other driver) or are empty."""
    if not entry.driver_ok:
        return "FT232H (inny sterownik)"
    return "FT232H" if not entry.configured else pins.PRODUCT_DESCRIPTION
