"""Events published by the device service (delivered to the GUI by ``gui/bridge.py``)."""

from dataclasses import dataclass
from enum import Enum


class DeviceState(Enum):
    """Device state machine (doc/app/architektura.md, chapter 3)."""

    NONE = "BRAK"
    DETECTED = "WYKRYTE"
    DRIVER_ERROR = "BŁĄD_STEROWNIKA"
    IDLE = "BEZCZYNNE"
    BUSY_INTERNAL = "ZAJĘTE_WEWN"
    RELEASED = "ZWOLNIONE"


@dataclass(frozen=True)
class StateChanged:
    state: DeviceState
    serial: str
    message: str = ""


@dataclass(frozen=True)
class LinesChanged:
    """Control word read in the idle state (2 Hz polling) or before an operation."""

    value: int
    vref_ok: bool
    i2c_vcc_ok: bool


@dataclass(frozen=True)
class JobStarted:
    title: str


@dataclass(frozen=True)
class JobProgress:
    fraction: float
    text: str


@dataclass(frozen=True)
class LogLine:
    source: str
    """"uniprog" or the tool name."""
    text: str
    level: str = "info"
    """"debug", "info", "warning", "error"."""


@dataclass(frozen=True)
class JobFinished:
    title: str
    ok: bool
    cancelled: bool
    message: str
    duration_s: float


@dataclass(frozen=True)
class EepromRead:
    """Result of ``DeviceService.read_eeprom``: image or error message."""

    serial: str
    data: bytes | None
    message: str = ""


@dataclass(frozen=True)
class BoardTestState:
    """Board test: state written (``ok``) or refused by an interlock (``message``)."""

    value: int
    outputs: int
    ok: bool
    message: str = ""


Event = (
    StateChanged
    | LinesChanged
    | JobStarted
    | JobProgress
    | LogLine
    | JobFinished
    | EepromRead
    | BoardTestState
)
