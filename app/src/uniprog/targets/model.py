"""Target profiles and project presets (doc/app/dane.md, chapters 2-3)."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from uniprog.targets.connectors import Interface

ENGINES: frozenset[str] = frozenset(
    {
        "openocd",
        "openfpgaloader",
        "spi-builtin",
        "flashrom",
        "i2c-builtin",
        "stm32-uart",
        "esptool",
        "updi",
        "msp430-bsl",
    }
)
ENGINES_LATER: frozenset[str] = frozenset()
"""Engines listed in profiles but not yet available (none since the own flashrom build)."""

OPERATIONS: frozenset[str] = frozenset(
    {
        "identify",
        "program",
        "verify",
        "erase",
        "read",
        "reset",
        "scan",
        "load-sram",
        "program-flash",
        "unprotect",
        "rdp-unlock",
        "option-bytes",
    }
)

INTERFACE_ENGINES: dict[Interface, frozenset[str]] = {
    Interface.SWD: frozenset({"openocd"}),
    Interface.JTAG: frozenset({"openocd", "openfpgaloader"}),
    Interface.SPI: frozenset({"spi-builtin", "flashrom"}),
    Interface.I2C: frozenset({"i2c-builtin"}),
    Interface.UART: frozenset({"stm32-uart", "esptool", "updi", "msp430-bsl"}),
}


@dataclass(frozen=True)
class Family:
    id: str
    name: str
    params: dict[str, Any] = field(default_factory=dict)
    """Engine-specific fields (target_cfg, flash_driver, size, page, ...)."""


@dataclass(frozen=True)
class Profile:
    id: str
    name: str
    category: str
    interface: Interface
    connectors: tuple[str, ...]
    engines: tuple[str, ...]
    operations: tuple[str, ...]
    notes: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    labels: dict[str, str] = field(default_factory=dict)
    """"{connector}.{pin}" -> label."""
    host_reset: bool = False
    aux: str = ""
    """Role of TC2050 pin 7 (AUX) the program may drive: "boot0" (WF-22), "jtagsel"
    (Gowin JTAGSEL_N held low by the openFPGALoader cable ``uniprog``, WF-31)."""
    speed_default: int | None = None
    speed_max: int | None = None
    baud: int = 115_200
    """UART profiles: default baud rate."""
    line: str = "8N1"
    """UART profiles: character frame ("8N1", "8E1", "8E2")."""
    entry: str = ""
    """UART profiles: entry sequence on the 10-pin connector (``core/uart_entry.py``)."""
    families: tuple[Family, ...] = ()
    order: int = 100
    """Position within the category on the target list."""
    source: str = ""

    def family(self, family_id: str) -> Family | None:
        return next((f for f in self.families if f.id == family_id), None)

    def labels_for(self, connector_id: str) -> dict[int, str]:
        prefix = f"{connector_id}."
        return {
            int(key[len(prefix) :]): value
            for key, value in self.labels.items()
            if key.startswith(prefix)
        }


@dataclass
class Preset:
    """Named project setup stored in ``*.uniprog.toml`` (WF-70, WF-71)."""

    name: str = ""
    profile: str = ""
    family: str = ""
    connector: str = ""
    engine: str = ""
    programmer_serial: str = ""
    files: dict[str, str] = field(default_factory=dict)
    """Key -> path as stored in the file (relative to the preset directory)."""
    options: dict[str, Any] = field(default_factory=dict)
    sequence: list[dict[str, Any]] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)
    """Unknown top-level keys, written back unchanged."""
    path: Path | None = None
