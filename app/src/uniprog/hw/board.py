"""Programmer access interfaces (doc/app/architektura.md, chapter 4).

``Board`` is implemented by the pyftdi driver (stage M5) and by the simulator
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


class Session(Protocol):
    @property
    def control(self) -> ControlPort: ...

    def close(self) -> None: ...


class Board(Protocol):
    @property
    def serial(self) -> str: ...

    def open_gpio(self) -> Session: ...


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
    """Hardware access placeholder until the pyftdi driver (stage M5)."""

    def scan(self) -> list[DeviceInfo]:
        return []

    def open(self, serial: str) -> Board:
        from uniprog.errors import DeviceError

        raise DeviceError("Obsługa sprzętu nie jest jeszcze dostępna.", serial)
