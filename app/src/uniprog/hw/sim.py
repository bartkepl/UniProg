"""Simulated programmer (doc/app/testy.md, chapter 2).

Used by tests and by the demonstration mode (``--sim``). The input lines ``VREF_OK``
and ``I2C_VCC_OK`` are set from outside; every GPIO write is recorded so tests can
check the order of mode transitions (doc/app/sprzet.md, chapter 3).
"""

import threading
from dataclasses import dataclass, field

from uniprog.errors import DeviceError
from uniprog.hw import pins
from uniprog.hw.board import DeviceInfo

SIM_SERIAL = "UP000000"


@dataclass
class SimLines:
    """Board state shared by the simulated board and its sessions."""

    value: int = 0
    inputs: int = 0
    """VREF_OK / I2C_VCC_OK levels set by the test or the demo menu."""
    history: list[tuple[int, int]] = field(default_factory=list)
    """(value, mask) of every write in order."""


class SimControlPort:
    def __init__(self, board: "SimBoard") -> None:
        self._board = board

    def read(self) -> int:
        self._board.check_alive()
        lines = self._board.lines
        inputs_mask = pins.VREF_OK | pins.I2C_VCC_OK
        return (lines.value & ~inputs_mask) | (lines.inputs & inputs_mask)

    def write(self, value: int, mask: int) -> None:
        self._board.check_alive()
        lines = self._board.lines
        lines.value = (lines.value & ~mask) | (value & mask)
        lines.history.append((value & mask, mask))


class SimSession:
    def __init__(self, board: "SimBoard") -> None:
        self._board = board
        self.control = SimControlPort(board)
        self.closed = False

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            self._board.session_closed()


class SimBoard:
    def __init__(self, serial: str = SIM_SERIAL) -> None:
        self.serial = serial
        self.lines = SimLines(value=pins.resistor_default())
        self.lost = False
        self._lock = threading.Lock()
        self._open_sessions = 0

    def open_gpio(self) -> SimSession:
        self.check_alive()
        with self._lock:
            if self._open_sessions:
                raise DeviceError("Programator jest już otwarty.", self.serial)
            self._open_sessions += 1
        return SimSession(self)

    def session_closed(self) -> None:
        with self._lock:
            self._open_sessions = max(0, self._open_sessions - 1)
        # Without a session the FT232H returns to UART mode: resistors define the lines.
        self.lines.value = pins.resistor_default()

    @property
    def is_open(self) -> bool:
        return self._open_sessions > 0

    def check_alive(self) -> None:
        if self.lost:
            raise DeviceError("Utracono połączenie z programatorem.", self.serial)

    def set_input(self, mask: int, present: bool) -> None:
        if present:
            self.lines.inputs |= mask
        else:
            self.lines.inputs &= ~mask


class SimProvider:
    """Provides one simulated programmer."""

    def __init__(self, board: SimBoard | None = None) -> None:
        self.board = board or SimBoard()
        self.connected = True

    def scan(self) -> list[DeviceInfo]:
        if not self.connected or self.board.lost:
            return []
        return [DeviceInfo(self.board.serial, pins.PRODUCT_DESCRIPTION, True, True)]

    def open(self, serial: str) -> SimBoard:
        if serial != self.board.serial or not self.connected:
            raise DeviceError("Nie znaleziono programatora.", serial)
        return self.board
