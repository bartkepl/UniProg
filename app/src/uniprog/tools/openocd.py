"""OpenOCD: adapter configuration, operation commands, output parser (narzedzia.md, 2)."""

import re
from dataclasses import dataclass, field
from pathlib import Path

from uniprog.hw import pins
from uniprog.targets.connectors import Interface
from uniprog.tools import stm32_options


def _hex(value: int) -> str:
    return f"0x{value:04x}"


def adapter_config(
    interface: Interface,
    serial: str = "",
    speed_khz: int | None = None,
    aux: bool = False,
    boot0: int | None = None,
) -> str:
    """Adapter configuration generated from ``hw/pins.py`` (narzedzia.md 2.1).

    ``boot0`` (WF-22): AUX driven to this level from the adapter initialisation to the
    end of the session (``layout_init`` with ``AUX_DIR = 1``), also across resets."""
    if interface not in (Interface.SWD, Interface.JTAG):
        raise ValueError(f"OpenOCD does not handle {interface}")
    swd = interface is Interface.SWD
    init = pins.OPENOCD_INIT_SWD if swd else pins.OPENOCD_INIT_JTAG
    if boot0 is not None:
        aux = True
        init |= pins.AUX_DIR | (pins.AUX_DATA if boot0 else 0)
    direction = pins.OPENOCD_DIR_AUX if aux else pins.OPENOCD_DIR
    nsrst = pins.OPENOCD_NSRST_SWD if swd else pins.OPENOCD_NSRST_JTAG
    lines = [
        "# Uniprog adapter configuration - generated from hw/pins.py, do not edit.",
        "adapter driver ftdi",
        f"ftdi vid_pid {_hex(pins.UNIPROG_VID)} {_hex(pins.UNIPROG_PID)}",
    ]
    if serial:
        lines.append(f"adapter serial {serial}")
    else:
        lines.append(f'ftdi device_desc "{pins.PRODUCT_DESCRIPTION}"')
    lines += [
        "ftdi channel 0",
        f"ftdi layout_init {_hex(init)} {_hex(direction)}",
        f"ftdi layout_signal nSRST -oe {_hex(nsrst)}",
        f"ftdi layout_signal LED -data {_hex(pins.OPENOCD_LED)}",
    ]
    if swd:
        lines += [
            f"ftdi layout_signal SWD_EN -data {_hex(pins.OPENOCD_SWD_EN)}",
            f"ftdi layout_signal SWDIO_OE -data {_hex(pins.OPENOCD_SWDIO_OE)}",
        ]
    if aux:
        lines.append(
            f"ftdi layout_signal AUX -data {_hex(pins.OPENOCD_AUX_DATA)} "
            f"-oe {_hex(pins.OPENOCD_AUX_OE)}"
        )
    lines += [
        f"transport select {'swd' if swd else 'jtag'}",
        f"adapter speed {speed_khz or (4000 if swd else 6000)}",
        "reset_config srst_only",
    ]
    return "\n".join(lines) + "\n"


FW_FILES = {
    "uniprog-swd.cfg": Interface.SWD,
    "uniprog-jtag.cfg": Interface.JTAG,
}


def write_fw_configs(folder: Path) -> list[Path]:
    """Reference files in ``fw/openocd`` (compared with the generator by a test)."""
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for name, interface in FW_FILES.items():
        path = folder / name
        path.write_text(adapter_config(interface), encoding="utf-8", newline="\n")
        written.append(path)
    return written


def tcl_path(path: Path) -> str:
    """Absolute path for a Tcl command: forward slashes inside braces."""
    return "{" + path.resolve().as_posix() + "}"


def commands(
    operation: str,
    family: dict[str, object],
    file: Path | None = None,
    address: int | None = None,
) -> str:
    """Tcl command string for ``-c`` (narzedzia.md 2.2)."""
    driver = str(family.get("flash_driver", ""))
    addr = f" 0x{address:08x}" if address is not None else ""
    match operation:
        case "identify":
            return "init; shutdown"
        case "program":
            assert file is not None
            return f"program {tcl_path(file)}{addr} verify reset exit"
        case "verify":
            assert file is not None
            return f"init; reset halt; verify_image {tcl_path(file)}{addr}; reset run; shutdown"
        case "erase":
            if driver:
                erase = f"{driver} mass_erase 0"
            else:
                erase = str(family.get("erase_cmd") or "flash erase_sector 0 0 last")
            return f"init; reset halt; {erase}; reset run; shutdown"
        case "read":
            assert file is not None
            return f"init; reset halt; flash read_bank 0 {tcl_path(file)}; reset run; shutdown"
        case "reset":
            return "init; reset run; shutdown"
        case "rdp-unlock":
            if not driver:
                raise ValueError("RDP unlock needs flash_driver in the family")
            return f"init; reset halt; {driver} unlock 0; reset halt; shutdown"
        case "option-bytes":
            if driver in _OPTIONS_READ:
                return f"init; reset halt; {driver} options_read 0; reset run; shutdown"
            if driver in _OPTION_READ_REG:
                reg = family.get("option_reg", _OPTION_READ_REG[driver])
                assert isinstance(reg, int)
                return f"init; reset halt; {driver} option_read 0 0x{reg:02x}; reset run; shutdown"
            raise ValueError(f"option bytes not supported by flash driver {driver!r}")
    raise ValueError(f"unknown OpenOCD operation {operation}")


_OPTIONS_READ = ("stm32f1x", "stm32f2x")
_OPTION_READ_REG = {"stm32l4x": 0x20, "stm32h7x": 0x1C}
"""Drivers reading single option registers: default register offset (FLASH_OPTR / OPTSR_CUR)."""


def supports(operation: str, family: dict[str, object]) -> bool:
    """Whether the family has what the operation needs (GUI disables the button otherwise)."""
    driver = str(family.get("flash_driver", ""))
    if operation == "rdp-unlock":
        return bool(driver)
    if operation in ("option-bytes", "option-bytes-write"):
        return driver in _OPTIONS_READ or driver in _OPTION_READ_REG
    return True


@dataclass
class OpenOcdParser:
    """Progress and result from OpenOCD output lines (narzedzia.md 2.3)."""

    progress: float = 0.0
    verified: bool = False
    verify_failed: bool = False
    error: str = ""
    info: list[str] = field(default_factory=list)
    options: list[str] = field(default_factory=list)
    """Option bytes lines of options_read / option_read (tools/stm32_options.py)."""
    dpidr: str = ""
    examination_failed: bool = False
    access_locked: bool = False
    """Debug access denied by the target (nRF52 UICR APPROTECT)."""

    _STEPS = (
        ("** Programming Started **", 0.10),
        ("** Programming Finished **", 0.70),
        ("** Verify Started **", 0.75),
    )
    _INFO = re.compile(
        r"(DPIDR 0x[0-9a-fA-F]+|tap/device found: .*|Cortex-M\S* \S+ processor detected"
        r"|device id = 0x[0-9a-fA-F]+|flash size = .*)"
    )

    def feed(self, line: str) -> float | None:
        """Process one line; returns a new progress value or None."""
        for marker, value in self._STEPS:
            if marker in line:
                self.progress = value
                return value
        if "** Verified OK **" in line or re.search(r"verified \d+ bytes", line):
            self.verified = True
            self.progress = 1.0
            return 1.0
        if "checksum mismatch" in line or "Verify Failed" in line:
            self.verify_failed = True
        dpidr = re.search(r"DPIDR (0x[0-9a-fA-F]+)", line)
        if dpidr:
            self.dpidr = dpidr.group(1).upper().replace("0X", "0x")
        if "Examination failed" in line or "examination failed" in line:
            self.examination_failed = True
        if "AP lock engaged" in line or "Debug access is denied" in line:
            self.access_locked = True
        if line.startswith("Error: ") and not self.error:
            self.error = line.removeprefix("Error: ").strip()
        info = self._INFO.search(line)
        if info:
            self.info.append(info.group(1))
        if stm32_options.is_option_line(line):
            self.options.append(line.removeprefix("Info : ").strip())
        return None

    def failure(self) -> str:
        """Reason the core was not reachable, also when OpenOCD exits with code 0."""
        link = f"połączenie SWD/JTAG działa (DPIDR {self.dpidr}), " if self.dpidr else ""
        if self.access_locked:
            return (
                f"Układ zablokowany: {link}dostęp debugera do rdzenia i pamięci jest "
                "wyłączony (nRF52: UICR APPROTECT). Zdjęcie blokady kasuje cały układ."
            )
        if self.examination_failed:
            return f"Rdzeń niedostępny: {link}OpenOCD nie zbadał rdzenia ({self.error})."
        return ""
