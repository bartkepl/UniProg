"""UART loopback test (ADR 0015, ADR 0016 step U-1; TS-13).

A jumper connects TX (``TGT_CLK``: TC2030 pin 6, TC2050 pin 4) with RX (``TGT_TDO``:
TC2030 pin 4, TC2050 pin 6), VREF comes from a laboratory supply. Every baud rate sends
the same pattern and compares what comes back through U8, R59 and RXD (hardware
transport) or through U8, mux ch2 and ``MP_TDO`` (software transport, TS-14).
"""

from dataclasses import dataclass
from typing import Protocol

from uniprog.hw.uart import soft

LOOPBACK_BAUDS = (9600, 115_200, 460_800, 1_000_000, 2_000_000, 3_000_000)
SOFT_LOOPBACK_BAUDS = (9600, 19_200, 57_600, 115_200, 230_400)
"""Software transport (TS-14): rates up to twice ``soft.MAX_BAUD`` show the margin."""
PATTERN_SIZE = 256
TERMINAL_BAUDS = (9600, 19_200, 38_400, 57_600, 115_200, 230_400, 460_800, 921_600, 1_000_000)
DEFAULT_BAUD = 115_200


class Port(Protocol):
    @property
    def baudrate(self) -> int: ...

    def set_baudrate(self, baudrate: int) -> int: ...

    def write(self, data: bytes) -> None: ...

    def read(self, size: int, timeout_s: float) -> bytes: ...

    def purge(self) -> None: ...


@dataclass(frozen=True)
class LoopbackResult:
    requested: int
    actual: int
    sent: int
    received: int
    errors: int
    """Received bytes that differ from the pattern at the same position."""

    @property
    def ok(self) -> bool:
        return self.received == self.sent and self.errors == 0


def loopback_bauds(software: bool) -> tuple[int, ...]:
    return SOFT_LOOPBACK_BAUDS if software else LOOPBACK_BAUDS


def baud_refusal(baudrate: int, software: bool) -> str:
    """Reason to refuse a terminal session at ``baudrate``; empty when allowed."""
    if baudrate <= 0:
        return "Nieprawidłowa prędkość."
    if software and baudrate > soft.MAX_BAUD:
        return (
            f"Transport programowy obsługuje do {soft.MAX_BAUD} bit/s "
            "(płytka bez R59; wyższe prędkości wymagają R59 i transportu sprzętowego)."
        )
    return ""


def pattern(size: int = PATTERN_SIZE) -> bytes:
    """All byte values in a fixed order with 0x00, 0xFF, 0x55, 0xAA at the start."""
    head = bytes((0x00, 0xFF, 0x55, 0xAA))
    body = bytes(v for v in ((i * 97 + 13) & 0xFF for i in range(256)) if v not in head)
    return (head + body)[:size]


def transfer_timeout(size: int, baudrate: int) -> float:
    """Twice the frame time of ``size`` 8N1 bytes plus USB latency."""
    return 2 * size * 10 / max(baudrate, 1) + 0.25


def run_loopback(port: Port, bauds: tuple[int, ...] = LOOPBACK_BAUDS) -> list[LoopbackResult]:
    """Run the test at each baud rate and restore the previous one."""
    previous = port.baudrate
    data = pattern()
    results = []
    try:
        for baud in bauds:
            actual = port.set_baudrate(baud)
            port.purge()
            port.write(data)
            back = port.read(len(data), transfer_timeout(len(data), actual))
            errors = sum(1 for a, b in zip(data, back, strict=False) if a != b)
            results.append(LoopbackResult(baud, actual, len(data), len(back), errors))
    finally:
        port.set_baudrate(previous)
        port.purge()
    return results


def summary(results: list[LoopbackResult] | tuple[LoopbackResult, ...]) -> str:
    rows = []
    for r in results:
        verdict = "OK" if r.ok else "BŁĄD"
        rows.append(
            f"{r.requested:>9} bit/s (rzeczywista {r.actual}): {verdict}, "
            f"odebrano {r.received}/{r.sent}, błędnych {r.errors}"
        )
    return "\n".join(rows)
