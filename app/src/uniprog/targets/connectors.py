"""Connectors J1/J2/J4, their pinouts per interface and the drawing geometry.

Source: doc/uniprog.md chapter 2 (pinouts, nets) and the Tag-Connect footprint
drawings TC2030-IDC-NL / TC2050-IDC-NL (doc/uniprog.md, 21). The cables map pin n of the
programmer header to pin n of the Tag-Connect footprint, so one numbering serves
both sides. Tests compare this module with the tables in doc/uniprog.md.
"""

from dataclasses import dataclass
from enum import StrEnum


class Interface(StrEnum):
    SWD = "swd"
    JTAG = "jtag"
    SPI = "spi"
    I2C = "i2c"
    UART = "uart"


class PinRole(StrEnum):
    """Function class of a pin; determines the colour in the connection drawing."""

    VREF = "vref"  # supply / voltage reference
    GND = "gnd"
    CLOCK = "clock"
    OUT = "out"  # data from the programmer to the target
    IN = "in"  # data from the target to the programmer
    IO = "io"  # bidirectional data
    RESET = "reset"
    AUX = "aux"
    ADDR = "addr"  # address strap (A0-A2 of a 24Cxx), fixed by resistors
    NC = "nc"  # unused in this mode


@dataclass(frozen=True)
class Signal:
    name: str
    role: PinRole


@dataclass(frozen=True)
class Layout:
    """Pin positions in millimetres, x to the right, y downwards, top view."""

    positions: dict[int, tuple[float, float]]
    holes: tuple[tuple[float, float], ...] = ()
    """Non-plated alignment holes (Tag-Connect)."""
    pin1_mark: bool = False
    """Draw a pin-1 dot (SOIC-8)."""
    key: str = ""
    """Side of the header key slot: "left", "right" or ""."""


@dataclass(frozen=True)
class Connector:
    id: str
    ref: str
    title: str
    cable: str
    nets: dict[int, str]
    interfaces: tuple[Interface, ...]
    header: Layout
    """Programmer header, top view."""
    footprint: Layout
    """Target side: Tag-Connect footprint or SOIC-8 package, top view."""

    @property
    def pin_numbers(self) -> tuple[int, ...]:
        return tuple(sorted(self.nets))


def _idc_header(pin_count: int) -> Layout:
    """2-row IDC box header: rows (1, 2), (3, 4), ... at 2.54 mm pitch."""
    positions: dict[int, tuple[float, float]] = {}
    for row in range(pin_count // 2):
        positions[2 * row + 1] = (0.0, 2.54 * row)
        positions[2 * row + 2] = (2.54, 2.54 * row)
    return Layout(positions=positions, key="left")


def _tag_connect(top: tuple[int, ...], bottom: tuple[int, ...]) -> Layout:
    """Tag-Connect footprint, PCB top layer (TC20x0-IDC-NL drawings).

    Pins listed from the left; pitch 1.27 mm, rows at +-0.635 mm; one alignment hole
    on the left on the row axis, two on the right at +-1.016 mm.
    """
    x0 = -1.27 * (len(top) - 1) / 2
    positions: dict[int, tuple[float, float]] = {}
    for i, (upper, lower) in enumerate(zip(top, bottom, strict=True)):
        positions[upper] = (x0 + 1.27 * i, -0.635)
        positions[lower] = (x0 + 1.27 * i, 0.635)
    left = x0 - 1.27
    right = -x0 + 1.27
    holes = ((left, 0.0), (right, -1.016), (right, 1.016))
    return Layout(positions=positions, holes=holes)


def _soic8() -> Layout:
    """SOIC-8 top view: pins 1-4 on the left from the top, 5-8 on the right from the bottom."""
    positions: dict[int, tuple[float, float]] = {}
    for i in range(4):
        positions[i + 1] = (0.0, 1.27 * i)
        positions[8 - i] = (5.0, 1.27 * i)
    return Layout(positions=positions, pin1_mark=True)


_TAG_IFACES = (Interface.SWD, Interface.JTAG, Interface.SPI, Interface.UART)

TC2030 = Connector(
    id="tc2030",
    ref="J1",
    title="TC2030 (6-pin)",
    cable="TC2030-IDC-NL",
    nets={
        1: "VREF_IN",
        2: "TGT_DIO",
        3: "TGT_P3",
        4: "TGT_TDO",
        5: "GND",
        6: "TGT_CLK",
    },
    interfaces=_TAG_IFACES,
    header=_idc_header(6),
    footprint=_tag_connect(top=(2, 4, 6), bottom=(1, 3, 5)),
)

TC2050 = Connector(
    id="tc2050",
    ref="J2",
    title="TC2050 (10-pin)",
    cable="TC2050-IDC-NL",
    nets={
        1: "VREF_IN",
        2: "TGT_DIO",
        3: "GND",
        4: "TGT_CLK",
        5: "GND",
        6: "TGT_TDO",
        7: "TGT_AUX",
        8: "TGT_TDI",
        9: "GND",
        10: "TGT_RST",
    },
    interfaces=_TAG_IFACES,
    header=_idc_header(10),
    footprint=_tag_connect(top=(10, 9, 8, 7, 6), bottom=(1, 2, 3, 4, 5)),
)

SOIC8 = Connector(
    id="soic8",
    ref="J4",
    title="SOIC-8 (I2C)",
    cable="klips SOIC-8 / adapter z podstawką",
    nets={
        1: "I2C_A0",
        2: "I2C_A1",
        3: "I2C_A2",
        4: "GND",
        5: "I2C_SDA",
        6: "I2C_SCL",
        7: "I2C_WP",
        8: "I2C_VCC",
    },
    interfaces=(Interface.I2C,),
    header=_idc_header(8),
    footprint=_soic8(),
)

CONNECTORS: dict[str, Connector] = {c.id: c for c in (TC2030, TC2050, SOIC8)}

_R = PinRole
_VREF = Signal("VREF", _R.VREF)
_GND = Signal("GND", _R.GND)
DASH = "\u2013"
"""Unused pin, en dash as in doc/uniprog.md chapter 2."""

SIGNALS: dict[Interface, dict[str, dict[int, Signal]]] = {
    Interface.SWD: {
        "tc2030": {
            1: _VREF,
            2: Signal("SWDIO", _R.IO),
            3: Signal("nRESET", _R.RESET),
            4: Signal("SWO (nieużywany)", _R.NC),
            5: _GND,
            6: Signal("SWCLK", _R.CLOCK),
        },
        "tc2050": {
            1: _VREF,
            2: Signal("SWDIO", _R.IO),
            3: _GND,
            4: Signal("SWCLK", _R.CLOCK),
            5: _GND,
            6: Signal("SWO (nieużywany)", _R.NC),
            7: Signal("AUX", _R.AUX),
            8: Signal("\u2013", _R.NC),  # en dash as in doc/uniprog.md 2.2
            9: _GND,
            10: Signal("nRESET", _R.RESET),
        },
    },
    Interface.JTAG: {
        "tc2030": {
            1: _VREF,
            2: Signal("TMS", _R.OUT),
            3: Signal("TDI", _R.OUT),
            4: Signal("TDO", _R.IN),
            5: _GND,
            6: Signal("TCK", _R.CLOCK),
        },
        "tc2050": {
            1: _VREF,
            2: Signal("TMS", _R.OUT),
            3: _GND,
            4: Signal("TCK", _R.CLOCK),
            5: _GND,
            6: Signal("TDO", _R.IN),
            7: Signal("AUX", _R.AUX),
            8: Signal("TDI", _R.OUT),
            9: _GND,
            10: Signal("nRESET", _R.RESET),
        },
    },
    Interface.SPI: {
        "tc2030": {
            1: _VREF,
            2: Signal("CS#", _R.OUT),
            3: Signal("MOSI", _R.OUT),
            4: Signal("MISO", _R.IN),
            5: _GND,
            6: Signal("SCK", _R.CLOCK),
        },
        "tc2050": {
            1: _VREF,
            2: Signal("CS#", _R.OUT),
            3: _GND,
            4: Signal("SCK", _R.CLOCK),
            5: _GND,
            6: Signal("MISO", _R.IN),
            7: Signal("AUX", _R.AUX),
            8: Signal("MOSI", _R.OUT),
            9: _GND,
            10: Signal("RST hosta", _R.RESET),
        },
    },
    # UART (ADR 0015): wires from the header to the target UART (Custom connection);
    # the target RX goes to TXD, the target TX to RXD.
    Interface.UART: {
        "tc2030": {
            1: _VREF,
            2: Signal(DASH, _R.NC),
            3: Signal(DASH, _R.NC),
            4: Signal("RXD", _R.IN),
            5: _GND,
            6: Signal("TXD", _R.OUT),
        },
        "tc2050": {
            1: _VREF,
            2: Signal(DASH, _R.NC),
            3: _GND,
            4: Signal("TXD", _R.OUT),
            5: _GND,
            6: Signal("RXD", _R.IN),
            7: Signal("AUX", _R.AUX),
            8: Signal(DASH, _R.NC),
            9: _GND,
            10: Signal("nRESET", _R.RESET),
        },
    },
    Interface.I2C: {
        "soic8": {
            1: Signal("A0", _R.ADDR),
            2: Signal("A1", _R.ADDR),
            3: Signal("A2", _R.ADDR),
            4: _GND,
            5: Signal("SDA", _R.IO),
            6: Signal("SCL", _R.CLOCK),
            7: Signal("WP", _R.OUT),
            8: Signal("VCC", _R.VREF),
        },
    },
}


def signals(
    connector_id: str, interface: Interface, labels: dict[int, str] | None = None
) -> dict[int, Signal]:
    """Signals on the connector pins for an interface, with optional profile labels.

    A label replaces the signal name; a label on an unused pin turns it into AUX.
    """
    base = SIGNALS[interface][connector_id]
    if not labels:
        return dict(base)
    result = dict(base)
    for pin, label in labels.items():
        role = base[pin].role
        if role is PinRole.NC:
            role = PinRole.AUX
        result[pin] = Signal(label, role)
    return result
