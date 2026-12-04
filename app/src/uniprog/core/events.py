"""Events published by the device service (delivered to the GUI by ``gui/bridge.py``)."""

from dataclasses import dataclass
from enum import Enum

from uniprog.core.uart import LoopbackResult
from uniprog.hw.variant import Detection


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
class EepromWritten:
    """Result of ``DeviceService.write_eeprom`` (WF-04): ``data`` is the image read back."""

    serial: str
    ok: bool
    message: str = ""
    backup: str = ""
    data: bytes | None = None


@dataclass(frozen=True)
class BoardTestState:
    """Board test: state written (``ok``) or refused by an interlock (``message``)."""

    value: int
    outputs: int
    ok: bool
    message: str = ""


@dataclass(frozen=True)
class VariantDetected:
    """Result of the R59 detection (hw/variant.py, ADR 0016)."""

    serial: str
    detection: Detection


@dataclass(frozen=True)
class UartState:
    """UART session opened (``open``) or closed; ``message`` explains a refusal or error."""

    open: bool
    baudrate: int = 0
    message: str = ""
    software: bool = False
    """Software transport (synchronous bitbang, ADR 0016 U-2) instead of the FT232H UART."""


@dataclass(frozen=True)
class BridgeState:
    """RFC 2217 bridge session (ADR 0016, U-4) opened on TCP ``port`` or closed."""

    open: bool
    port: int = 0
    message: str = ""
    software: bool = False


@dataclass(frozen=True)
class UartData:
    """Bytes received in the UART session."""

    data: bytes


@dataclass(frozen=True)
class UartLoopback:
    """Loopback test results, one per baud rate (TS-13)."""

    results: tuple[LoopbackResult, ...]


Event = (
    StateChanged
    | LinesChanged
    | JobStarted
    | JobProgress
    | LogLine
    | JobFinished
    | EepromRead
    | EepromWritten
    | BoardTestState
    | VariantDetected
    | UartState
    | UartData
    | UartLoopback
    | BridgeState
)
