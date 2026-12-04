"""AVR UPDI over the programmer UART (ADR 0016, step U-5): tinyAVR 0/1/2, megaAVR 0.

UPDI is a one-wire half-duplex link, frame 8E2. Wiring: TXD through a resistor
(1 kOhm) to the UPDI pin, RXD directly on the UPDI pin, so every transmitted byte comes
back as an echo, which the driver reads and compares (collision check). Sources:
Microchip ATtiny817 and ATmega4809 datasheets, chapters "UPDI" (instruction set,
control/status space, keys) and "NVMCTRL" (NVM controller version 0).
"""

import time
from collections.abc import Callable
from typing import Protocol

from uniprog.errors import DeviceError
from uniprog.hw.uart import LineFormat

LINE = LineFormat("E", 2)
BREAK_BAUD = 300
"""A 0x00 frame at 300 bit/s keeps the line low for 30 ms (BREAK >= 24.6 ms)."""
SYNCH = 0x55
ACK = 0x40

# Instructions
LDS, STS, LD, ST, LDCS, STCS, REPEAT, KEY = 0x00, 0x40, 0x20, 0x60, 0x80, 0xC0, 0xA0, 0xE0
ADDR16 = 0x04
DATA8, DATA16 = 0x00, 0x01
PTR_INC = 0x04
PTR_ADDR = 0x08
SIB16 = 0x05
"""KEY with the SIB bit, 16 bytes."""

# Control/status space
STATUSA, CTRLA, CTRLB = 0x00, 0x02, 0x03
ASI_KEY_STATUS, ASI_RESET_REQ, ASI_SYS_STATUS = 0x07, 0x08, 0x0B
RESET_SIGNATURE = 0x59
KEY_NVMPROG = b"NVMProg "
KEY_CHIPERASE = b"NVMErase"
KEY_STATUS_NVMPROG = 0x10
KEY_STATUS_CHIPERASE = 0x08
SYS_NVMPROG = 0x08
SYS_LOCKSTATUS = 0x01

# NVM controller version 0
NVMCTRL = 0x1000
NVM_CTRLA, NVM_STATUS = NVMCTRL + 0x00, NVMCTRL + 0x02
CMD_ERWP, CMD_PBC = 0x03, 0x04
STATUS_BUSY = 0x03
STATUS_WRERROR = 0x04
SIGNATURE = 0x1100

SIGNATURES = {
    0x1E9123: "ATtiny202",
    0x1E9122: "ATtiny204",
    0x1E9121: "ATtiny212",
    0x1E9120: "ATtiny214",
    0x1E9227: "ATtiny402",
    0x1E9226: "ATtiny404",
    0x1E9225: "ATtiny406",
    0x1E9223: "ATtiny412",
    0x1E9222: "ATtiny414",
    0x1E9221: "ATtiny416",
    0x1E9220: "ATtiny417",
    0x1E922C: "ATtiny424",
    0x1E9322: "ATtiny814",
    0x1E9321: "ATtiny816",
    0x1E9320: "ATtiny817",
    0x1E9329: "ATtiny824",
    0x1E9422: "ATtiny1614",
    0x1E9421: "ATtiny1616",
    0x1E9420: "ATtiny1617",
    0x1E942A: "ATtiny1624",
    0x1E9521: "ATtiny3216",
    0x1E9522: "ATtiny3217",
    0x1E9528: "ATtiny3224",
    0x1E9530: "ATmega3208",
    0x1E9531: "ATmega3209",
    0x1E9650: "ATmega4808",
    0x1E9651: "ATmega4809",
}
"""Signature row bytes 0-2 (datasheets, "Signature bytes")."""

TIMEOUT_S = 0.2
NVM_TIMEOUT_S = 1.0


class Link(Protocol):
    """The part of ``UartLink`` the driver uses."""

    @property
    def port(self) -> "Port": ...

    def set_baudrate(self, baudrate: int) -> int: ...


class Port(Protocol):
    def write(self, data: bytes) -> None: ...

    def read(self, size: int, timeout_s: float) -> bytes: ...

    def purge(self) -> None: ...


class Updi:
    def __init__(
        self, link: Link, baudrate: int, sleep: Callable[[float], None] = time.sleep
    ) -> None:
        self._link = link
        self._baudrate = baudrate
        self._sleep = sleep
        self.sib = ""

    # --- physical layer ---------------------------------------------------------------

    def _send(self, data: bytes) -> None:
        port = self._link.port
        port.write(data)
        echo = port.read(len(data), TIMEOUT_S + len(data) * 0.001)
        if echo != data:
            raise DeviceError(
                "UPDI: brak echa na linii — sprawdź połączenie TXD przez rezystor z UPDI i RXD.",
                f"sent {data.hex()} echo {echo.hex()}",
            )

    def _receive(self, size: int) -> bytes:
        data = self._link.port.read(size, TIMEOUT_S + size * 0.001)
        if len(data) != size:
            raise DeviceError("UPDI: układ nie odpowiada.", f"{len(data)}/{size} B")
        return data

    def _ack(self, what: str) -> None:
        if self._receive(1) != bytes([ACK]):
            raise DeviceError(f"UPDI: brak potwierdzenia ({what}).", what)

    def double_break(self) -> None:
        """Two BREAK characters reset the UPDI state machine (datasheet "BREAK")."""
        self._link.set_baudrate(BREAK_BAUD)
        port = self._link.port
        port.purge()
        port.write(b"\x00\x00")
        port.read(2, 0.2)
        self._link.set_baudrate(self._baudrate)
        port.purge()

    # --- instructions -------------------------------------------------------------------

    def ldcs(self, address: int) -> int:
        self._send(bytes([SYNCH, LDCS | address]))
        return self._receive(1)[0]

    def stcs(self, address: int, value: int) -> None:
        self._send(bytes([SYNCH, STCS | address, value]))

    def lds(self, address: int) -> int:
        self._send(bytes([SYNCH, LDS | ADDR16 | DATA8]) + address.to_bytes(2, "little"))
        return self._receive(1)[0]

    def sts(self, address: int, value: int) -> None:
        self._send(bytes([SYNCH, STS | ADDR16 | DATA8]) + address.to_bytes(2, "little"))
        self._ack("adres STS")
        self._send(bytes([value]))
        self._ack("dane STS")

    def _pointer(self, address: int) -> None:
        self._send(bytes([SYNCH, ST | PTR_ADDR | DATA16]) + address.to_bytes(2, "little"))
        self._ack("wskaźnik")

    def _repeat(self, count: int) -> None:
        self._send(bytes([SYNCH, REPEAT, count - 1]))

    def read_block(self, address: int, size: int) -> bytes:
        """Up to 256 bytes through the pointer with post-increment."""
        self._pointer(address)
        if size > 1:
            self._repeat(size)
        self._send(bytes([SYNCH, LD | PTR_INC | DATA8]))
        return self._receive(size)

    def write_block(self, address: int, data: bytes) -> None:
        self._pointer(address)
        if len(data) > 1:
            self._repeat(len(data))
        self._send(bytes([SYNCH, ST | PTR_INC | DATA8]))
        for byte in data:
            self._send(bytes([byte]))
            self._ack("zapis bufora")

    def key(self, key: bytes) -> None:
        self._send(bytes([SYNCH, KEY]) + key[::-1])

    def read_sib(self) -> str:
        self._send(bytes([SYNCH, KEY | SIB16]))
        return self._receive(16).decode("ascii", "replace").strip()

    # --- sessions -----------------------------------------------------------------------

    def connect(self) -> str:
        self.double_break()
        self.stcs(CTRLB, 0x08)  # CCDETDIS: no collision detection on the shared line
        self.stcs(CTRLA, 0x80)  # IBDLY: inter-byte delay for the echo
        if self.ldcs(STATUSA) >> 4 == 0:
            raise DeviceError("UPDI: nieprawidłowa wersja interfejsu.", "STATUSA")
        self.sib = self.read_sib()
        return self.sib

    def _reset(self) -> None:
        self.stcs(ASI_RESET_REQ, RESET_SIGNATURE)
        self.stcs(ASI_RESET_REQ, 0x00)

    def _wait_sys(self, mask: int, value: int, what: str) -> None:
        deadline = time.monotonic() + NVM_TIMEOUT_S
        while self.ldcs(ASI_SYS_STATUS) & mask != value:
            if time.monotonic() > deadline:
                raise DeviceError(f"UPDI: przekroczony czas ({what}).", what)
            self._sleep(0.01)

    def enter_programming(self) -> None:
        status = self.ldcs(ASI_SYS_STATUS)
        if status & SYS_NVMPROG:
            return
        if status & SYS_LOCKSTATUS:
            raise DeviceError(
                "Układ jest zablokowany (LOCKBITS) — odczyt i zapis wymagają skasowania całości."
            )
        self.key(KEY_NVMPROG)
        if not self.ldcs(ASI_KEY_STATUS) & KEY_STATUS_NVMPROG:
            raise DeviceError("UPDI: klucz NVMPROG nie został przyjęty.", "ASI_KEY_STATUS")
        self._reset()
        self._wait_sys(SYS_NVMPROG, SYS_NVMPROG, "tryb programowania")

    def chip_erase(self) -> None:
        """Erase flash, EEPROM (unless EESAVE) and the lock bits; works on a locked part."""
        self.key(KEY_CHIPERASE)
        if not self.ldcs(ASI_KEY_STATUS) & KEY_STATUS_CHIPERASE:
            raise DeviceError("UPDI: klucz CHIPERASE nie został przyjęty.", "ASI_KEY_STATUS")
        self._reset()
        self._wait_sys(SYS_LOCKSTATUS, 0, "kasowanie")

    def leave(self) -> None:
        self._reset()
        self.stcs(CTRLB, 0x0C)  # UPDIDIS: the pin returns to its function

    def signature(self) -> int:
        return int.from_bytes(self.read_block(SIGNATURE, 3), "big")

    def _nvm_wait(self) -> None:
        deadline = time.monotonic() + NVM_TIMEOUT_S
        while (status := self.lds(NVM_STATUS)) & STATUS_BUSY:
            if time.monotonic() > deadline:
                raise DeviceError("UPDI: kontroler NVM zajęty zbyt długo.", hex(status))
            self._sleep(0.001)
        if status & STATUS_WRERROR:
            raise DeviceError("UPDI: błąd zapisu NVM (WRERROR).", hex(status))

    def write_page(self, address: int, data: bytes) -> None:
        self._nvm_wait()
        self.sts(NVM_CTRLA, CMD_PBC)
        self._nvm_wait()
        self.write_block(address, data)
        self.sts(NVM_CTRLA, CMD_ERWP)
        self._nvm_wait()

    def read(self, address: int, size: int, progress: Callable[[int], None] | None = None) -> bytes:
        out = bytearray()
        while len(out) < size:
            n = min(256, size - len(out))
            out += self.read_block(address + len(out), n)
            if progress is not None:
                progress(len(out))
        return bytes(out)


def describe(signature: int) -> str:
    return SIGNATURES.get(signature, f"sygnatura 0x{signature:06X}")
