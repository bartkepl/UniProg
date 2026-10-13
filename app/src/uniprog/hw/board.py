"""Programmer access interfaces (doc/app/architektura.md, chapter 4).

``Board`` is implemented by the pyftdi driver (doc/app/plan.md, M5) and by the simulator
(``hw/sim.py``). Only the device thread (``core/device.py``) calls these objects.
"""

from dataclasses import dataclass
from typing import Protocol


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

    def exchange(self, out: bytes, read_length: int = 0) -> bytes:
        """One CS# frame: send ``out``, then read ``read_length`` bytes."""
        ...

    def set_frequency(self, hz: float) -> float: ...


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


@dataclass(frozen=True)
class DeviceInfo:
    """A programmer seen on USB."""

    serial: str
    description: str
    configured: bool
    """False for an FT232H with an empty EEPROM (0403:6014, ADR 0014)."""
    driver_ok: bool
    """False when the device cannot be opened through libusb (no WinUSB, ADR 0011)."""


class BoardProvider(Protocol):
    """Enumerates programmers and opens them by serial number."""

    def scan(self) -> list[DeviceInfo]: ...

    def open(self, serial: str) -> Board: ...


class NoHardwareProvider:
    """Hardware access placeholder until the pyftdi driver is available (M5)."""

    def scan(self) -> list[DeviceInfo]:
        return []

    def open(self, serial: str) -> Board:
        from uniprog.errors import DeviceError

        raise DeviceError("Obsługa sprzętu nie jest jeszcze dostępna.", serial)
