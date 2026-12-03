"""UART entry sequences and the UART link of a job (ADR 0016, step U-3).

The FT232H cannot drive the control lines in UART mode (doc/uniprog.md, chapter 13), so
reset (``RST10_DIR`` -> TC2050 pin 10, open drain) and AUX (TC2050 pin 7: BOOT0, GPIO0,
TEST) are set in a short GPIO session on the same programmer: the link closes the UART
port, opens the GPIO session with the lines held, and reopens the port when all lines are
released. Released means the default state: reset off, AUX not driven (the target's own
resistor defines the pin).
"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

from uniprog.errors import DeviceError
from uniprog.hw import pins
from uniprog.hw.board import Board, Session, UartPort
from uniprog.hw.uart import FORMAT_8N1, LineFormat

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EntryStep:
    reset: bool
    """Pin 10 held low."""
    aux: bool | None
    """Level driven on pin 7; None: not driven."""
    ms: int
    """Time the state is held."""


SEQUENCES: dict[str, tuple[EntryStep, ...]] = {
    # STM32 system memory boot (AN2606): BOOT0 = 1 sampled at the end of reset.
    "stm32-boot0": (EntryStep(True, True, 20), EntryStep(False, True, 80)),
    # ESP ROM download mode: GPIO0 = 0 at the end of reset (esptool "classic reset").
    "esp-download": (EntryStep(True, False, 100), EntryStep(False, False, 60)),
    # MSP430 BSL entry with shared JTAG pins (SLAU319, figure "BSL entry sequence"):
    # two TEST pulses while RST is low, RST rises with TEST high.
    "msp430-bsl": (
        EntryStep(True, False, 10),
        EntryStep(True, True, 1),
        EntryStep(True, False, 1),
        EntryStep(True, True, 1),
        EntryStep(False, True, 5),
        EntryStep(False, False, 50),
    ),
    # Plain reset: the target starts its application (after programming).
    "reset": (EntryStep(True, None, 20),),
}
"""Named sequences; a profile names one in ``entry`` (doc/app/dane.md)."""


def control_word(reset: bool, aux: bool | None) -> int:
    value = pins.DEFAULT
    if reset:
        value |= pins.RST10_DIR
    if aux is not None:
        value |= pins.AUX_DIR | (pins.AUX_DATA if aux else 0)
    return value


class UartLink:
    """UART port of a job with control of reset and AUX between transfers.

    The port opens lazily; ``set_pins`` with any line active closes it and holds the
    lines in a GPIO session, all lines released return to the port.
    """

    def __init__(
        self,
        board: Board,
        baudrate: int,
        line: LineFormat = FORMAT_8N1,
        software: bool = False,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._board = board
        self._baudrate = baudrate
        self.line = line
        self.software = software
        self._sleep = sleep
        self._port: UartPort | None = None
        self._gpio: Session | None = None
        self.held: tuple[bool, bool | None] = (False, None)
        """Lines held at the moment: (reset, aux)."""

    @property
    def baudrate(self) -> int:
        return self._port.baudrate if self._port is not None else self._baudrate

    @property
    def port(self) -> UartPort:
        if self._port is None:
            self._release_gpio()
            if self.software:
                self._port = self._board.open_soft_uart(self._baudrate, self.line)
            else:
                self._port = self._board.open_uart(self._baudrate, self.line)
        return self._port

    def set_baudrate(self, baudrate: int) -> int:
        self._baudrate = baudrate
        if self._port is not None:
            self._baudrate = self._port.set_baudrate(baudrate)
        return self._baudrate

    def set_pins(self, reset: bool, aux: bool | None) -> None:
        self.held = (reset, aux)
        if not reset and aux is None:
            self._release_gpio()
            return
        if self._port is not None:
            self._close_port()
        if self._gpio is None:
            self._gpio = self._board.open_gpio()
            control = self._gpio.control
            set_outputs = getattr(control, "set_outputs", None)
            if set_outputs is not None:
                set_outputs(pins.CONTROL_OUT_AUX)
        self._gpio.control.write(control_word(reset, aux), pins.CONTROL_OUT_AUX)

    def enter(self, steps: tuple[EntryStep, ...]) -> None:
        """Run an entry sequence; the lines are released at the end."""
        try:
            for step in steps:
                self.set_pins(step.reset, step.aux)
                self._sleep(step.ms / 1000)
        finally:
            self.set_pins(False, None)

    def close(self) -> None:
        self._close_port()
        self._release_gpio()

    def _close_port(self) -> None:
        port = self._port
        self._port = None
        if port is not None:
            try:
                port.close()
            except DeviceError:
                log.debug("UART close failed", exc_info=True)

    def _release_gpio(self) -> None:
        session = self._gpio
        self._gpio = None
        if session is None:
            return
        try:
            control = session.control
            control.write(pins.DEFAULT, pins.CONTROL_OUT_AUX)
            set_outputs = getattr(control, "set_outputs", None)
            if set_outputs is not None:
                set_outputs(pins.CONTROL_OUT)
        finally:
            session.close()
