"""esptool: commands over the RFC 2217 bridge and output parser (doc/app/narzedzia.md, 6).

esptool (Espressif, GPL-2.0) runs as a separate program from the tool manager (ADR 0016,
step U-4). It reaches the target through ``rfc2217://127.0.0.1:<port>`` served by the
program (``core/uart_bridge.py``); RTS / DTR map to reset and AUX = GPIO0, so the
default reset sequence of esptool enters the ROM download mode on the 10-pin connector.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

ROM_BAUD = 115_200
"""Baud rate of the ESP ROM bootloader; esptool switches to ``--baud`` after the stub."""


def port_url(port: int) -> str:
    return f"rfc2217://127.0.0.1:{port}"


def arguments(
    operation: str,
    port: int,
    baud: int,
    file: Path | None = None,
    address: int = 0,
    reset_lines: bool = True,
    chip: str = "auto",
) -> list[str]:
    """esptool v5 command line; ``reset_lines`` False: the user starts the ROM by hand."""
    before = "default-reset" if reset_lines else "no-reset"
    after = "hard-reset" if reset_lines else "no-reset"
    args = ["--chip", chip, "--port", port_url(port), "--baud", str(baud)]
    args += ["--before", before, "--after", after]
    if operation == "identify":
        return [*args, "flash-id"]
    if operation == "erase":
        return [*args, "erase-flash"]
    if operation == "reset":
        return [*args[:-2], "--after", "hard-reset", "run"]
    assert file is not None
    if operation == "read":
        return [*args, "read-flash", "0", "ALL", str(file)]
    if operation == "program":
        return [*args, "write-flash", f"0x{address:X}", str(file)]
    if operation == "verify":
        return [*args, "verify-flash", f"0x{address:X}", str(file)]
    raise ValueError(f"unknown esptool operation {operation}")


@dataclass
class EsptoolParser:
    progress: float = 0.0
    error: str = ""
    info: list[str] = field(default_factory=list)

    _PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s?%")
    _INFO = ("Chip is", "Chip type", "Detected flash size", "MAC:", "Features", "Crystal")

    def feed(self, line: str) -> float | None:
        text = line.strip()
        if text.startswith(self._INFO):
            self.info.append(text)
        lowered = text.lower()
        if "fatal error occurred" in lowered:
            self.error = text.split(":", 1)[1].strip() if ":" in text else text
            if "failed to connect" in lowered:
                self.error += " — sprawdź GPIO0 / reset (złącze 10-pin), TX/RX i VREF."
        elif lowered.startswith("error") and not self.error:
            self.error = text
        if text.startswith(("Writing at", "Reading", "Erasing", "Verifying")):
            match = self._PERCENT.search(text)
            if match:
                value = min(float(match.group(1)) / 100, 1.0) * 0.95
                if value > self.progress:
                    self.progress = value
                    return value
        if text.startswith(("Hash of data verified", "Verification successful", "Read ")):
            self.progress = 1.0
            return 1.0
        if text.startswith(("Chip erase completed", "Flash memory erased")):
            self.progress = 1.0
            return 1.0
        return None
