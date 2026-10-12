"""Mode transitions of the control lines (doc/app/sprzet.md, chapter 3).

The order of the writes matters: the mux must switch before translator U12 drives
its A side, and the I2C buffer is enabled only on an idle bus with the memory
supplied. Interlocks BL-3, BL-4, BL-5 and BL-7 are enforced here.
"""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from uniprog.errors import InterlockError
from uniprog.hw import pins
from uniprog.hw.board import ControlPort

ADBUS = 0x00FF
ACBUS = 0xFF00
POWER_SETTLE_S = 0.010

MSG_NO_SUPPLY = (
    "Brak zasilania pamięci na J4.8. Zasil pamięć z płytki albo włącz zasilanie z programatora."
)
MSG_SUPPLY_FAILED = (
    "Brak napięcia na J4.8 po włączeniu zasilania z programatora — zwarcie "
    "lub przeciążenie. Zasilanie wyłączone."
)


def enter_i2c(
    control: ControlPort,
    allow_power: bool,
    log: Callable[[str], None] = lambda _: None,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """Switch to I2C; returns True when the programmer supplies the memory."""
    # 2. ACBUS: mux to SWD/I2C path, activity LED
    control.write(pins.MODE_SWD | pins.LED_ACT, pins.MODE_SWD | pins.LED_ACT)
    # 3. ADBUS: U12 as input (pin 3 not driven), U7 as output
    control.write(pins.DIO_DIR, pins.J1P3_DIR | pins.DIO_DIR)
    # 4. supply
    powered_by_us = False
    if control.read() & pins.I2C_VCC_OK:
        log("Pamięć zasilana z płytki (I2C VCC obecne) — zasilanie z programatora wyłączone.")
    elif not allow_power:
        raise InterlockError(MSG_NO_SUPPLY, "BL-5")
    else:
        control.write(pins.I2C_PWR_EN, pins.I2C_PWR_EN)
        sleep(POWER_SETTLE_S)
        if not control.read() & pins.I2C_VCC_OK:
            control.write(0, pins.I2C_PWR_EN)
            raise InterlockError(MSG_SUPPLY_FAILED, "BL-4")
        powered_by_us = True
        log("Pamięć zasilana z programatora (ok. 3.0 V).")
    # 5. buffer on (bus idle)
    control.write(pins.I2C_EN, pins.I2C_EN)
    return powered_by_us


def exit_i2c(control: ControlPort) -> None:
    """Return from I2C to DEFAULT (also used in ``finally``)."""
    control.write(0, pins.I2C_EN)
    control.write(0, pins.I2C_WP_LO | pins.I2C_PWR_EN)
    control.write(pins.J1P3_DIR | pins.DIO_DIR, pins.J1P3_DIR | pins.DIO_DIR)
    control.write(0, pins.MODE_SWD | pins.LED_ACT)


@contextmanager
def write_protect_forced_low(control: ControlPort) -> Iterator[None]:
    """``I2C_WP_LO = 1`` only for the duration of a write step (BL-7)."""
    control.write(pins.I2C_WP_LO, pins.I2C_WP_LO)
    try:
        yield
    finally:
        control.write(0, pins.I2C_WP_LO)


def enter_spi(control: ControlPort, host_reset: bool) -> None:
    """DEFAULT (mux to JTAG/SPI) or SPI_HOST_RESET; activity LED on."""
    state = pins.SPI_HOST_RESET if host_reset else pins.DEFAULT
    control.write(state | pins.LED_ACT, pins.CONTROL_OUT)


def exit_spi(control: ControlPort) -> None:
    control.write(pins.DEFAULT, pins.CONTROL_OUT)
