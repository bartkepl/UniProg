"""Diagnostic report: one text file with everything needed to analyse a problem.

Built from data collected by the GUI (program and library versions, USB devices,
driver state, control lines, EEPROM image with the template comparison, board test
results, tool versions, end of the program log). Contains no user files and no
credentials.
"""

import platform
import sys
from dataclasses import dataclass, field
from datetime import datetime
from importlib import metadata
from pathlib import Path

from uniprog import __version__
from uniprog.hw import ft_eeprom, pins
from uniprog.hw.board import DeviceInfo

PACKAGES = ("PySide6", "pyftdi", "pyusb", "libusb-package", "velopack")
LOG_TAIL_LINES = 300


@dataclass
class DiagnosticData:
    simulated: bool = False
    state: str = ""
    serial: str = ""
    devices: list[DeviceInfo] = field(default_factory=list)
    lines: int | None = None
    eeprom: bytes | None = None
    eeprom_error: str = ""
    board_test: str = ""
    tools: str = ""
    log_file: Path | None = None
    variant: str = ""
    """Board variant setting and last R59 detection (ADR 0016)."""
    uart: str = ""
    """Last UART loopback test summary (TS-13)."""


def _versions() -> list[str]:
    rows = [
        f"Uniprog {__version__}",
        f"Python {sys.version.split()[0]} ({platform.architecture()[0]})",
        f"System {platform.platform()}",
    ]
    for package in PACKAGES:
        try:
            rows.append(f"{package} {metadata.version(package)}")
        except metadata.PackageNotFoundError:
            rows.append(f"{package}: brak")
    return rows


def _device_rows(devices: list[DeviceInfo]) -> list[str]:
    if not devices:
        return ["(brak urządzeń 1209:0001 i 0403:6014)"]
    return [
        f"{d.serial}  {d.vid:04X}:{d.pid:04X}  {d.description}  "
        f"konfiguracja={'Uniprog' if d.configured else 'brak'}  "
        f"sterownik={'WinUSB' if d.driver_ok else 'inny / brak dostępu'}"
        for d in devices
    ]


def _line_rows(value: int) -> list[str]:
    levels = pins.describe(value)
    return [f"0x{value:04X}"] + [
        f"  {line.pin:7} {line.net:11} {levels[line.net]}" for line in pins.LINES
    ]


def _eeprom_rows(data: bytes | None, error: str) -> list[str]:
    if data is None:
        return [error or "(nie odczytano)"]
    rows = []
    try:
        checks = ft_eeprom.compare(ft_eeprom.decode(data))
    except ValueError as exc:
        rows.append(f"(błąd dekodowania: {exc})")
    else:
        for check in checks:
            mark = "OK " if check.ok else ("ERR" if check.critical else "UWG")
            rows.append(f"{mark} {check.field}: {check.actual} (wzorzec: {check.expected})")
    rows.append("")
    rows.append(ft_eeprom.hexdump(data))
    return rows


def _log_tail(path: Path | None) -> list[str]:
    if path is None or not path.exists():
        return ["(brak pliku logu)"]
    try:
        text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        return [f"(nie można odczytać {path}: {exc})"]
    return text[-LOG_TAIL_LINES:]


def build(data: DiagnosticData) -> str:
    sections: list[tuple[str, list[str]]] = [
        ("Wersje", _versions()),
        (
            "Programator",
            [
                f"tryb: {'symulacja' if data.simulated else 'sprzęt'}",
                f"stan: {data.state or '-'}",
                f"wybrany: {data.serial or '-'}",
                f"wariant płytki: {data.variant or '-'}",
            ],
        ),
        ("Urządzenia USB", _device_rows(data.devices)),
        ("Linie sterujące", _line_rows(data.lines) if data.lines is not None else ["(brak)"]),
        ("EEPROM FT232H", _eeprom_rows(data.eeprom, data.eeprom_error)),
        ("Test płytki", data.board_test.splitlines() or ["(nie wykonano)"]),
        ("Test pętli zwrotnej UART", data.uart.splitlines() or ["(nie wykonano)"]),
        ("Narzędzia zewnętrzne", data.tools.splitlines() or ["(brak danych)"]),
        ("Log programu (końcówka)", _log_tail(data.log_file)),
    ]
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    out = [f"Raport diagnostyczny Uniprog — {stamp}", ""]
    for title, rows in sections:
        out.append(f"== {title} ==")
        out.extend(rows)
        out.append("")
    return "\n".join(out)
