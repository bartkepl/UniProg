"""FT232H EEPROM image: decode, compare with the Uniprog template, build (doc/app/sprzet.md, 6).

Layout of the FT232H image (93LC56B, 256 bytes, little-endian words):

- 0x00 bits 3:0 port type (0 = UART), bit 4 VCP driver; 0x01 bit 7 suspend on ACBUS7 low,
- 0x02-0x07 VID, PID, release; 0x08 bit 5 remote wakeup, bit 6 self powered;
  0x09 max power / 2 mA; 0x0A bit 2 pull-down in suspend, bit 3 serial number enabled,
- 0x0E / 0x10 / 0x12 string pointers (offset, length) of manufacturer, product, serial,
- 0x18-0x1C ACBUS0-9 functions, one nibble each (0 = TRISTATE, FT_PROG "Tristate-PU"),
- 0x1E EEPROM chip type (0x56 = 93C56),
- 0x5C-0x5D and 0x8A: undocumented bytes written by FT_PROG (``FTPROG_FIXED``); with
  0x00 there, the internal regulators of FT232H rev. A board UP000001 gave VCCD 3.64 V
  and VCORE 2.01 V instead of 3.3 / 1.8 V (doc/uruchomienie-rev-a.md, U2),
- 0xFE-0xFF checksum over 0x00-0xFD (FTDI algorithm, ``Ftdi.calc_eeprom_checksum``).

The module is pure: it works on bytes and is tested without hardware.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from uniprog.hw import pins

SIZE = 256
STRINGS_START = 0xA0
"""String descriptors area used by FTDI tools for FT232H."""
CBUS_OFFSET = 0x18
CBUS_TRISTATE = 0
CBUS_CHECKED = (0, 1, 2, 3, 4, 5, 6, 8, 9)
"""ACBUS pins configured as TRISTATE (doc/uniprog.md, chapter 6); ACBUS7 is GPIOH7."""
MAX_POWER_MA = 500
CHIP_TYPE_93C56 = 0x56
FTPROG_FIXED = {0x5C: 0x02, 0x5D: 0x03, 0x8A: 0x48}
"""Undocumented bytes as written by FT_PROG for FT232H; required (see module docstring)."""

CBUS_NAMES = {
    0: "Tristate-PU",
    1: "TXLED#",
    2: "RXLED#",
    3: "TX&RXLED#",
    4: "PWREN#",
    5: "SLEEP#",
    6: "DRIVE_0",
    7: "DRIVE_1",
    8: "I/O Mode",
    9: "TXDEN",
    10: "CLK30",
    11: "CLK15",
    12: "CLK7.5",
}
PORT_TYPES = {0: "RS232 UART", 1: "245 FIFO", 2: "CPU FIFO", 4: "OPTO Isolate", 8: "FT1248"}


def checksum(data: bytes) -> int:
    """FTDI EEPROM checksum over ``data`` (even length)."""
    value = 0xAAAA
    for index in range(0, len(data), 2):
        word = data[index] | (data[index + 1] << 8)
        value ^= word
        value = ((value << 1) & 0xFFFF) | (value >> 15)
    return value


@dataclass(frozen=True)
class EepromConfig:
    blank: bool
    vid: int
    pid: int
    port_type: int
    vcp_driver: bool
    suspend_acbus7: bool
    remote_wakeup: bool
    self_powered: bool
    max_power_ma: int
    suspend_pull_down: bool
    serial_enabled: bool
    manufacturer: str
    product: str
    serial: str
    cbus: tuple[int, ...]
    checksum_ok: bool
    ftprog_fixed_ok: bool = True


def _string(data: bytes, pointer: int) -> str:
    offset, length = data[pointer], data[pointer + 1]
    if not length or length == 0xFF:
        return ""
    offset &= SIZE - 1
    body = data[offset + 2 : offset + length]
    return body.decode("utf-16-le", errors="replace")


def decode(data: bytes) -> EepromConfig:
    if len(data) < SIZE:
        raise ValueError(f"EEPROM image too short: {len(data)} bytes")
    data = bytes(data[:SIZE])
    blank = all(b == 0xFF for b in data)
    stored = data[SIZE - 2] | (data[SIZE - 1] << 8)
    cbus = tuple((data[CBUS_OFFSET + i // 2] >> (4 * (i % 2))) & 0x0F for i in range(10))
    return EepromConfig(
        blank=blank,
        vid=data[0x02] | (data[0x03] << 8),
        pid=data[0x04] | (data[0x05] << 8),
        port_type=data[0x00] & 0x0F,
        vcp_driver=bool(data[0x00] & 0x10),
        suspend_acbus7=bool(data[0x01] & 0x80),
        remote_wakeup=bool(data[0x08] & 0x20),
        self_powered=bool(data[0x08] & 0x40),
        max_power_ma=data[0x09] * 2,
        suspend_pull_down=bool(data[0x0A] & 0x04),
        serial_enabled=bool(data[0x0A] & 0x08),
        manufacturer="" if blank else _string(data, 0x0E),
        product="" if blank else _string(data, 0x10),
        serial="" if blank else _string(data, 0x12),
        cbus=cbus,
        checksum_ok=not blank and checksum(data[: SIZE - 2]) == stored,
        ftprog_fixed_ok=all(data[o] == v for o, v in FTPROG_FIXED.items()),
    )


@dataclass(frozen=True)
class Check:
    """One template field: FT_PROG location, expected and actual value."""

    field: str
    where: str
    expected: str
    actual: str
    ok: bool
    critical: bool = True
    """False for fields that do not affect operation (manufacturer string)."""


def _yes(value: bool) -> str:
    return "włączone" if value else "wyłączone"


def compare(config: EepromConfig) -> list[Check]:
    """Compare a decoded image with the template of doc/uniprog.md chapter 6."""
    if config.blank:
        return [Check("Zawartość", "-", "konfiguracja Uniprog", "pusty EEPROM (0xFF)", False)]
    checks = [
        Check(
            "VID / PID",
            "USB Device Descriptors",
            f"{pins.UNIPROG_VID:04X} / {pins.UNIPROG_PID:04X}",
            f"{config.vid:04X} / {config.pid:04X}",
            (config.vid, config.pid) == (pins.UNIPROG_VID, pins.UNIPROG_PID),
        ),
        Check(
            "Product Description",
            "USB String Descriptors",
            pins.PRODUCT_DESCRIPTION,
            config.product or "(brak)",
            config.product == pins.PRODUCT_DESCRIPTION,
        ),
        Check(
            "Manufacturer",
            "USB String Descriptors",
            pins.PRODUCT_DESCRIPTION,
            config.manufacturer or "(brak)",
            config.manufacturer == pins.PRODUCT_DESCRIPTION,
            critical=False,
        ),
        Check(
            "Serial Number",
            "USB String Descriptors",
            f"włączone, {pins.SERIAL_PREFIX} + 6 cyfr",
            f"{_yes(config.serial_enabled)}, {config.serial or '(brak)'}",
            config.serial_enabled and valid_serial(config.serial),
        ),
        Check(
            "Port A Hardware",
            "Hardware Specific",
            PORT_TYPES[0],
            PORT_TYPES.get(config.port_type, f"0x{config.port_type:X}"),
            config.port_type == 0,
        ),
        Check(
            "Port A Driver",
            "Hardware Specific",
            "D2XX Direct",
            "Virtual COM Port" if config.vcp_driver else "D2XX Direct",
            not config.vcp_driver,
        ),
        Check(
            "Suspend on ACBus7 Low",
            "Hardware Specific",
            _yes(False),
            _yes(config.suspend_acbus7),
            not config.suspend_acbus7,
        ),
        Check(
            "Pull-down IO Pins in USB Suspend",
            "Hardware Specific",
            _yes(False),
            _yes(config.suspend_pull_down),
            not config.suspend_pull_down,
        ),
        Check(
            "Remote Wakeup",
            "USB Config Descriptor",
            _yes(False),
            _yes(config.remote_wakeup),
            not config.remote_wakeup,
        ),
        Check(
            "Power",
            "USB Config Descriptor",
            f"Bus Powered, {MAX_POWER_MA} mA",
            f"{'Self' if config.self_powered else 'Bus'} Powered, {config.max_power_ma} mA",
            not config.self_powered and config.max_power_ma == MAX_POWER_MA,
        ),
    ]
    checks.append(
        # Not shown by FT_PROG; wrong values raise the FT232H supply rails above spec.
        Check(
            "Bajty nieopisane (0x5C, 0x5D, 0x8A)",
            "- (zapisuje FT_PROG)",
            " ".join(f"{v:02X}" for v in FTPROG_FIXED.values()),
            "zgodne" if config.ftprog_fixed_ok else "niezgodne",
            config.ftprog_fixed_ok,
        )
    )
    for pin in CBUS_CHECKED:
        value = config.cbus[pin]
        checks.append(
            Check(
                f"C{pin}",
                "Hardware Specific → IO Controls",
                CBUS_NAMES[CBUS_TRISTATE],
                CBUS_NAMES.get(value, f"0x{value:X}"),
                value == CBUS_TRISTATE,
            )
        )
    checks.append(
        # FT232H ignores an image with a wrong checksum (enumerates as 0403:6014): a
        # mismatch on a device seen with the Uniprog pair points at the check itself.
        Check(
            "Suma kontrolna",
            "-",
            "poprawna",
            "poprawna" if config.checksum_ok else "błędna",
            config.checksum_ok,
            critical=False,
        )
    )
    return checks


def all_ok(checks: list[Check]) -> bool:
    return all(c.ok for c in checks if c.critical)


def build_image(serial: str, manufacturer: str = pins.PRODUCT_DESCRIPTION) -> bytes:
    """Template image (doc/uniprog.md, chapter 6), byte for byte the image written by
    FT_PROG with the same settings; written by the program as a whole (ADR 0017)."""
    data = bytearray(SIZE)
    data[0x00] = 0x00  # RS232 UART, D2XX driver
    data[0x01] = 0x00  # suspend on ACBUS7 low disabled
    data[0x02:0x04] = pins.UNIPROG_VID.to_bytes(2, "little")
    data[0x04:0x06] = pins.UNIPROG_PID.to_bytes(2, "little")
    data[0x06:0x08] = (0x0900).to_bytes(2, "little")  # FT232H release
    data[0x08] = 0x80  # bus powered, no remote wakeup
    data[0x09] = MAX_POWER_MA // 2
    data[0x0A] = 0x08  # serial number enabled
    data[0x1E] = CHIP_TYPE_93C56
    for offset_fixed, value_fixed in FTPROG_FIXED.items():
        data[offset_fixed] = value_fixed
    offset = STRINGS_START
    for pointer, text in ((0x0E, manufacturer), (0x10, pins.PRODUCT_DESCRIPTION), (0x12, serial)):
        body = text.encode("utf-16-le")
        length = len(body) + 2
        data[pointer] = offset | 0x80
        data[pointer + 1] = length
        data[offset] = length
        data[offset + 1] = 0x03  # string descriptor
        data[offset + 2 : offset + length] = body
        offset += length
    for index in range(CBUS_OFFSET, CBUS_OFFSET + 5):
        data[index] = (CBUS_TRISTATE << 4) | CBUS_TRISTATE
    value = checksum(bytes(data[: SIZE - 2]))
    data[SIZE - 2 : SIZE] = value.to_bytes(2, "little")
    return bytes(data)


def hexdump(data: bytes, width: int = 16) -> str:
    """Text dump for the diagnostic report."""
    lines = []
    for offset in range(0, len(data), width):
        chunk = data[offset : offset + width]
        lines.append(f"{offset:04X}  " + " ".join(f"{b:02X}" for b in chunk))
    return "\n".join(lines)


# --- writing (WF-04) ------------------------------------------------------------------


def valid_serial(serial: str) -> bool:
    """Serial number format of doc/uniprog.md chapter 6: ``UP`` + 6 digits."""
    return len(serial) == 8 and serial.startswith(pins.SERIAL_PREFIX) and serial[2:].isdigit()


def next_serial(known: Iterable[str]) -> str:
    """First number above the highest valid one in ``known`` (``UP000001`` when none)."""
    numbers = [int(s[2:]) for s in known if valid_serial(s)]
    return f"{pins.SERIAL_PREFIX}{max(numbers, default=0) + 1:06d}"


def file_refusal(data: bytes) -> str:
    """Reason to refuse writing an image from a file; empty when it may be written.

    A wrong checksum makes FT232H ignore the EEPROM; wrong undocumented bytes raise the
    supply rails (module docstring). Both are refused.
    """
    if len(data) != SIZE:
        return f"Obraz ma {len(data)} B zamiast {SIZE} B."
    config = decode(data)
    if config.blank:
        return "Obraz jest pusty (same 0xFF)."
    if not config.checksum_ok:
        return "Błędna suma kontrolna obrazu."
    if not config.ftprog_fixed_ok:
        return "Bajty nieopisane 0x5C, 0x5D, 0x8A różnią się od obrazu FT_PROG."
    return ""


def changed_fields(old: bytes | None, new: bytes) -> list[str]:
    """Template fields whose value differs between two images (confirmation dialog)."""
    if old is None or len(old) < SIZE:
        return ["cały obraz"]
    before = {c.field: c.actual for c in compare(decode(old))}
    after = compare(decode(new))
    fields = [c.field for c in after if before.get(c.field) != c.actual]
    if not fields and bytes(old[:SIZE]) != bytes(new):
        fields.append("bajty poza polami wzorca")
    return fields
