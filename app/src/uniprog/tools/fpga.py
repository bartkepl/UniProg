"""openFPGALoader: commands and output parser (doc/app/narzedzia.md, chapter 3)."""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar

from uniprog.hw import pins

CABLE_V1 = "ft232"
"""Cable without AUX control: the lines outside JTAG keep their resistor state."""
CABLE_UNIPROG = "uniprog"
"""Cable of the own build (ADR 0012, patch 0001): Uniprog VID/PID, JTAG layout as in
OpenOCD, AUX driven low (``AUX_DIR = 1``, ``AUX_DATA = 0``) for Gowin JTAGSEL_N (WF-31)."""


def uniprog_cable_bytes() -> tuple[int, int, int, int]:
    """(low value, low direction, high value, high direction) of the ``uniprog`` cable,
    derived from ``hw/pins.py``; the patch in tools/openfpgaloader/patches must match."""
    value = pins.OPENOCD_INIT_JTAG | pins.AUX_DIR
    direction = pins.OPENOCD_DIR_AUX
    return value & 0xFF, direction & 0xFF, value >> 8, direction >> 8


def arguments(
    operation: str,
    serial: str,
    file: Path | None = None,
    freq_hz: int | None = None,
    verify: bool = True,
    cable: str = CABLE_V1,
) -> list[str]:
    args = [
        "-c",
        cable,
        "--vid",
        f"0x{pins.UNIPROG_VID:04x}",
        "--pid",
        f"0x{pins.UNIPROG_PID:04x}",
    ]
    if serial:
        args += ["--usb-serial-num", serial]
    if operation == "identify":
        return [*args, "--detect"]
    if freq_hz:
        args += ["--freq", str(freq_hz)]
    assert file is not None
    if operation == "load-sram":
        return [*args, str(file)]
    if operation == "program-flash":
        return [*args, "-f", *(["--verify"] if verify else []), str(file)]
    raise ValueError(f"unknown openFPGALoader operation {operation}")


@dataclass
class FpgaParser:
    progress: float = 0.0
    error: str = ""
    info: list[str] = field(default_factory=list)

    _PERCENT = re.compile(r"(Load SRAM|Writing|Erasing|Verifying).*?(\d+(?:\.\d+)?)%")
    _STAGE_WEIGHT: ClassVar[dict[str, tuple[float, float]]] = {
        "Erasing": (0.0, 0.3),
        "Writing": (0.3, 0.7),
        "Verifying": (0.7, 1.0),
    }

    def feed(self, line: str) -> float | None:
        match = self._PERCENT.search(line)
        if match:
            stage, percent = match.group(1), float(match.group(2)) / 100
            start, end = self._STAGE_WEIGHT.get(stage, (0.0, 1.0))
            self.progress = max(self.progress, start + (end - start) * percent)
            return self.progress
        lowered = line.lower()
        if f"{CABLE_UNIPROG} not found" in lowered:
            self.error = (
                "openFPGALoader bez kabla uniprog — zainstaluj openFPGALoader z menedżera "
                "narzędzi (build Uniprog, ADR 0012)."
            )
        if ("error" in lowered or "fail" in lowered) and not self.error:
            self.error = line.strip()
        if re.search(r"idcode|model|manufacturer|family", lowered):
            self.info.append(line.strip())
        return None
