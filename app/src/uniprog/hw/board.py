"""Programmer access interfaces (doc/app/architektura.md, chapter 4).

``Board`` is implemented by the pyftdi driver (``hw/ftdi_board.py``) and by the simulator
(``hw/sim.py``). Only the device thread (``core/device.py``) calls these objects.
"""

from dataclasses import dataclass
from typing import Protocol

from uniprog.hw import pins
from uniprog.hw.uart import FORMAT_8N1, LineFormat


class ControlPort(Protocol):
    """16-bit view of the ADBUS/ACBUS control lines available in the current session."""

    def read(self) -> int: ...

    def write(self, value: int, mask: int) -> None:
        """Set the lines in ``mask`` to the bits of ``value``; other lines keep their state."""
        ...


class I2cBus(Protocol):
    """I2C master (pyftdi I2cController, drive-zero) on ADBUS0-2."""

    def write(self, address: int, data: bytes) -> None:
        """Write transaction; raises DeviceError on NACK."""
        ...

    def write_read(self, address: int, data: bytes, length: int) -> bytes:
        """Write ``data`` then read ``length`` bytes with a repeated start."""
        ...

    def probe(self, address: int) -> bool:
        """True when the device acknowledges its address."""
        ...


class SpiBus(Protocol):
    """SPI master mode 0 on ADBUS0-3 (CS# = ADBUS3)."""

    def exchange(
        self, out: bytes, read_length: int = 0, start: bool = True, stop: bool = True
    ) -> bytes:
        """One CS# frame: send ``out``, then read ``read_length`` bytes. ``start=False``
        continues a frame left open by ``stop=False`` (CS# stays low in between, also
        across control line writes)."""
        ...

    def set_frequency(self, hz: float) -> float: ...


class UartPort(Protocol):
    """FT232H in UART mode (ADR 0015): TXD = ADBUS0 -> TGT_CLK, RXD = ADBUS1 <- R59 <- TDO_A.

    The control lines are not available in this mode: the external resistors define
    them (doc/uniprog.md, chapter 13). ``close`` leaves the FT232H in UART mode."""

    @property
    def baudrate(self) -> int:
        """Effective baud rate of the FT232H divider."""
        ...

    def set_baudrate(self, baudrate: int) -> int: ...

    def write(self, data: bytes) -> None: ...

    def read(self, size: int, timeout_s: float) -> bytes:
        """Up to ``size`` bytes; returns earlier when ``size`` bytes arrived."""
        ...

    def purge(self) -> None: ...

    def close(self) -> None: ...


class Session(Protocol):
    @property
    def control(self) -> ControlPort: ...

    def close(self) -> None: ...


class Board(Protocol):
    @property
    def serial(self) -> str: ...

    def open_gpio(self) -> Session: ...

    def open_i2c(self, frequency_hz: float) -> tuple[Session, I2cBus]:
        """I2C session; ``control`` covers bits 3-15 (ADBUS0-2 belong to the bus)."""
        ...

    def open_spi(self, frequency_hz: float) -> tuple[Session, SpiBus]:
        """SPI session; ``control`` covers bits 4-15 (ADBUS0-3 belong to the bus)."""
        ...

    def read_eeprom(self) -> bytes:
        """Configuration EEPROM image (256 bytes); allowed with the GPIO session open."""
        ...

    def write_eeprom(self, image: bytes) -> None:
        """Write the whole EEPROM image (256 bytes, checksum included); allowed with the
        GPIO session open. FT232H loads the new configuration after re-enumeration;
        the caller verifies the write by reading back."""
        ...

    def open_uart(self, baudrate: int, line: LineFormat = FORMAT_8N1) -> UartPort:
        """UART session (no flow control); no other session may be open."""
        ...

    def open_soft_uart(self, baudrate: int, line: LineFormat = FORMAT_8N1) -> UartPort:
        """Software UART on synchronous bitbang (ADR 0016, ``hw/uart/soft.py``): TX on
        ``MP_TCK``, RX from ``MP_TDO``, works without R59; no other session may be open."""
        ...


@dataclass(frozen=True)
class DeviceInfo:
    """A programmer seen on USB."""

    serial: str
    description: str
    configured: bool
    """False for an FT232H with an empty EEPROM (0403:6014, ADR 0014)."""
    driver_ok: bool
    """False when the device cannot be opened through libusb (no WinUSB, ADR 0011)."""
    vid: int = pins.UNIPROG_VID
    pid: int = pins.UNIPROG_PID


class BoardProvider(Protocol):
    """Enumerates programmers and opens them by serial number."""

    def scan(self) -> list[DeviceInfo]: ...

    def open(self, serial: str) -> Board: ...
