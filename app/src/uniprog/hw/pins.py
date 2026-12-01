"""GPIO map, mode states and USB identifiers of the Uniprog programmer.

Single source of truth in code for doc/uniprog.md chapters 6, 13, 14 and 17 and
doc/app/sprzet.md. The 16-bit control word maps bits 0-7 to ADBUS0-7 and bits 8-15
to ACBUS0-7. Tests compare this module with the tables in the documentation.
"""

from dataclasses import dataclass
from enum import Enum

# --- USB identifiers (ADR 0014) -------------------------------------------------

UNIPROG_VID = 0x1209
"""pid.codes VID used by Uniprog (test PID pool, no registration)."""
UNIPROG_PID = 0x0001
FTDI_VID = 0x0403
"""Factory identity of an FT232H with an empty EEPROM (programmer not configured)."""
FT232H_PID = 0x6014
PRODUCT_DESCRIPTION = "Uniprog"
SERIAL_PREFIX = "UP"


# --- control lines --------------------------------------------------------------


class Direction(Enum):
    """Direction of a line from the FT232H point of view in the GPIO session."""

    OUT = "out"
    IN = "in"
    MPSSE = "mpsse"


class Pull(Enum):
    """External resistor that defines the line state when the FT232H does not drive it."""

    UP = "up"
    DOWN = "down"
    NONE = "none"


@dataclass(frozen=True)
class Line:
    bit: int
    net: str
    pin: str
    direction: Direction
    pull: Pull
    resistor: str

    @property
    def mask(self) -> int:
        return 1 << self.bit

    @property
    def default_level(self) -> int | None:
        """Level set by the resistor alone (state without software), None if undefined."""
        if self.pull is Pull.UP:
            return 1
        if self.pull is Pull.DOWN:
            return 0
        return None


LINES: tuple[Line, ...] = (
    Line(0, "MP_TCK", "ADBUS0", Direction.MPSSE, Pull.UP, "R16"),
    Line(1, "MP_TDI", "ADBUS1", Direction.MPSSE, Pull.NONE, ""),
    Line(2, "MP_TDO", "ADBUS2", Direction.MPSSE, Pull.NONE, ""),
    Line(3, "MP_TMS", "ADBUS3", Direction.MPSSE, Pull.NONE, ""),
    Line(4, "DIO_DIR", "ADBUS4", Direction.OUT, Pull.UP, "R18"),
    Line(5, "J1P3_DIR", "ADBUS5", Direction.OUT, Pull.UP, "R19"),
    Line(6, "RST10_DIR", "ADBUS6", Direction.OUT, Pull.DOWN, "R20"),
    Line(7, "I2C_EN", "ADBUS7", Direction.OUT, Pull.DOWN, "R21"),
    Line(8, "MODE_SWD", "ACBUS0", Direction.OUT, Pull.DOWN, "R22"),
    Line(9, "AUX_DATA", "ACBUS1", Direction.IN, Pull.DOWN, "R23"),
    Line(10, "AUX_DIR", "ACBUS2", Direction.OUT, Pull.DOWN, "R24"),
    Line(11, "LED_ACT", "ACBUS3", Direction.OUT, Pull.NONE, ""),
    Line(12, "VREF_OK", "ACBUS4", Direction.IN, Pull.NONE, ""),
    Line(13, "I2C_VCC_OK", "ACBUS5", Direction.IN, Pull.NONE, ""),
    Line(14, "I2C_PWR_EN", "ACBUS6", Direction.OUT, Pull.DOWN, "R25"),
    Line(15, "I2C_WP_LO", "ACBUS7", Direction.OUT, Pull.DOWN, "R26"),
)

BY_NET: dict[str, Line] = {line.net: line for line in LINES}

MP_TCK = BY_NET["MP_TCK"].mask
MP_TDI = BY_NET["MP_TDI"].mask
MP_TDO = BY_NET["MP_TDO"].mask
MP_TMS = BY_NET["MP_TMS"].mask
DIO_DIR = BY_NET["DIO_DIR"].mask
J1P3_DIR = BY_NET["J1P3_DIR"].mask
RST10_DIR = BY_NET["RST10_DIR"].mask
I2C_EN = BY_NET["I2C_EN"].mask
MODE_SWD = BY_NET["MODE_SWD"].mask
AUX_DATA = BY_NET["AUX_DATA"].mask
AUX_DIR = BY_NET["AUX_DIR"].mask
LED_ACT = BY_NET["LED_ACT"].mask
VREF_OK = BY_NET["VREF_OK"].mask
I2C_VCC_OK = BY_NET["I2C_VCC_OK"].mask
I2C_PWR_EN = BY_NET["I2C_PWR_EN"].mask
I2C_WP_LO = BY_NET["I2C_WP_LO"].mask

MPSSE_PINS = MP_TCK | MP_TDI | MP_TDO | MP_TMS

CONTROL_OUT = sum(line.mask for line in LINES if line.direction is Direction.OUT)
"""Output mask of the GPIO session (sprzet.md, chapter 1)."""
CONTROL_OUT_AUX = CONTROL_OUT | AUX_DATA
"""Output mask when AUX is driven by the programmer."""
TEST_OUTPUTS = CONTROL_OUT | MP_TCK | MP_TDI | MP_TMS
"""Widest output set of the GPIO session (board test, translator checks); equals the
OpenOCD direction 0xCDFB. ADBUS2 (MP_TDO) stays an input: the mux drives it."""


# --- mode states (sprzet.md, chapter 2) ------------------------------------------

DEFAULT = DIO_DIR | J1P3_DIR
"""JTAG/SPI, translators U7 and U12 as outputs, I2C off; equals the resistor state."""
SPI_HOST_RESET = DEFAULT | RST10_DIR
I2C_IDLE = MODE_SWD | DIO_DIR | LED_ACT
I2C_ACTIVE = I2C_IDLE | I2C_EN


# --- OpenOCD adapter configuration (doc/uniprog.md 17.1-17.2) --------------------

OPENOCD_DIR = 0xCDFB
"""ADBUS0, 1, 3-7 and ACBUS0, 2, 3, 6, 7 as outputs."""
OPENOCD_DIR_AUX = OPENOCD_DIR | AUX_DATA
OPENOCD_INIT_SWD = DIO_DIR | MODE_SWD
OPENOCD_INIT_JTAG = MP_TMS | DIO_DIR | J1P3_DIR
OPENOCD_NSRST_SWD = J1P3_DIR | RST10_DIR
"""nRESET on pin 3 (6-pin) and pin 10 (10-pin) as an external OE (-oe mask)."""
OPENOCD_NSRST_JTAG = RST10_DIR
OPENOCD_SWDIO_OE = DIO_DIR
OPENOCD_SWD_EN = MODE_SWD
OPENOCD_LED = LED_ACT
OPENOCD_AUX_DATA = AUX_DATA
OPENOCD_AUX_OE = AUX_DIR


def resistor_default() -> int:
    """Control word given by the external resistors alone (doc/uniprog.md chapter 13)."""
    value = 0
    for line in LINES:
        if line.direction is Direction.OUT and line.default_level == 1:
            value |= line.mask
    return value


def describe(value: int) -> dict[str, int]:
    """Split a control word into named line levels (for logs and the board test)."""
    return {line.net: (value >> line.bit) & 1 for line in LINES}
