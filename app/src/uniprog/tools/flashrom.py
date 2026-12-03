"""flashrom: programmer string, commands and output parser (doc/app/narzedzia.md, 4).

Works only with the own build containing ``ft2232_spi:type=uniprog`` (ADR 0014,
tools/flashrom/patches): the official flashrom chooses VID/PID from a fixed table.
"""

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

FT232H_CLOCK_KHZ = 60_000
"""MPSSE clock with the divide-by-5 prescaler off; SCK = 60 MHz / divisor."""


def divisor(speed_khz: int | None) -> int:
    """Even divisor 2...131072 giving the highest SCK not above ``speed_khz``."""
    if not speed_khz:
        return 4
    value = math.ceil(FT232H_CLOCK_KHZ / speed_khz)
    value += value % 2
    return max(2, min(value, 131_072))


def programmer(serial: str, speed_khz: int | None, host_reset: bool) -> str:
    parts = ["ft2232_spi:type=uniprog"]
    if serial:
        parts.append(f"serial={serial}")
    parts.append(f"divisor={divisor(speed_khz)}")
    if host_reset:
        parts.append("gpiol2=H")  # RST10_DIR: host on the 10-pin connector held in reset
    return ",".join(parts)


def arguments(
    operation: str,
    serial: str,
    file: Path | None = None,
    speed_khz: int | None = None,
    verify: bool = True,
    host_reset: bool = False,
    chip: str = "",
) -> list[str]:
    args = ["-p", programmer(serial, speed_khz, host_reset)]
    if chip:
        args += ["-c", chip]
    if operation == "identify":
        return [*args, "--flash-name"]
    if operation == "erase":
        return [*args, "-E"]
    if operation == "unprotect":
        return [*args, "--wp-disable", "--wp-range=0,0"]
    assert file is not None
    if operation == "read":
        return [*args, "-r", str(file)]
    if operation == "program":
        return [*args, "-w", str(file), *([] if verify else ["-n"])]
    if operation == "verify":
        return [*args, "-v", str(file)]
    raise ValueError(f"unknown flashrom operation {operation}")


@dataclass
class FlashromParser:
    progress: float = 0.0
    error: str = ""
    info: list[str] = field(default_factory=list)
    candidates: list[str] = field(default_factory=list)
    """Chip names when several definitions match (choose one with ``-c``)."""

    _STAGES = (
        ("Reading flash", 0.1),
        ("Erasing and writing", 0.2),
        ("Erasing flash", 0.2),
        ("Verifying flash", 0.8),
    )

    def feed(self, line: str) -> float | None:
        text = line.strip()
        lowered = text.lower()
        if text.startswith("Found ") and "flash chip" in text:
            self.info.append(text)
        if lowered.startswith(("vendor=", "name=")) or 'name="' in lowered:
            self.info.append(text)
        if "multiple flash chip definitions match" in lowered:
            self.candidates = re.findall(r'"([^"]+)"', text)
            names = ", ".join(self.candidates)
            self.error = f"Pasuje kilka definicji układu ({names}) — wybierz nazwę układu."
        elif "no eeprom/flash device found" in lowered:
            self.error = "Nie wykryto pamięci (połączenie, VREF, prędkość)."
        elif ("failed" in lowered or lowered.startswith("error")) and not self.error:
            self.error = text
        for marker, value in self._STAGES:
            if text.startswith(marker) and value > self.progress:
                self.progress = value
                return value
        if text in ("VERIFIED.", "Erase/write done.") or text.endswith("done."):
            self.progress = 1.0
            return 1.0
        return None
