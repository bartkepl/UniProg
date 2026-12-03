"""STM32 system memory bootloader over USART (ST AN3155).

Frame 8E1, the host starts with 0x7F (automatic baud rate detection). Every command is
the code and its complement; the bootloader answers ACK (0x79) or NACK (0x1F). Data
blocks carry an XOR checksum. Used commands: GET (0x00), GET ID (0x02), READ MEMORY
(0x11), GO (0x21), WRITE MEMORY (0x31), ERASE (0x43) or EXTENDED ERASE (0x44), chosen by
the command list from GET.
"""

import time
from collections.abc import Callable
from typing import Protocol

from uniprog.errors import DeviceError
from uniprog.hw.uart import LineFormat

LINE = LineFormat("E", 1)
SYNC = 0x7F
ACK = 0x79
NACK = 0x1F
GET, GET_ID, READ, GO, WRITE, ERASE, EXT_ERASE = 0x00, 0x02, 0x11, 0x21, 0x31, 0x43, 0x44
BLOCK = 256
"""Largest READ / WRITE block."""
ACK_TIMEOUT_S = 1.0
ERASE_TIMEOUT_S = 40.0
"""Mass erase of 2 MiB parts; the bootloader answers only when done."""

PIDS = {
    0x410: "STM32F10x (medium density)",
    0x413: "STM32F405/407/415/417",
    0x415: "STM32L47x/48x",
    0x431: "STM32F411",
    0x435: "STM32L43x/44x",
    0x440: "STM32F030x8/05x",
    0x460: "STM32G07x/08x",
    0x461: "STM32L496/4A6",
    0x462: "STM32L45x/46x",
    0x464: "STM32L41x/42x",
    0x466: "STM32G03x/04x",
    0x468: "STM32G431/441",
    0x469: "STM32G47x/48x",
    0x470: "STM32L4R/4S",
    0x479: "STM32G491/4A1",
}
"""Product ID from GET ID (AN2606, table "Bootloader device-dependent parameters")."""


class Port(Protocol):
    def write(self, data: bytes) -> None: ...

    def read(self, size: int, timeout_s: float) -> bytes: ...

    def purge(self) -> None: ...


def checksum(data: bytes) -> int:
    value = 0
    for b in data:
        value ^= b
    return value


def _address(address: int) -> bytes:
    raw = address.to_bytes(4, "big")
    return raw + bytes([checksum(raw)])


class Stm32Bootloader:
    def __init__(self, port: Port, sleep: Callable[[float], None] = time.sleep) -> None:
        self._port = port
        self._sleep = sleep
        self.version = 0
        self.commands: bytes = b""

    # --- link -----------------------------------------------------------------------

    def connect(self, attempts: int = 3) -> None:
        """Send 0x7F until the bootloader answers; a NACK means it is already synced."""
        for _ in range(attempts):
            self._port.purge()
            self._port.write(bytes([SYNC]))
            answer = self._port.read(1, ACK_TIMEOUT_S)
            if answer in (bytes([ACK]), bytes([NACK])):
                return
            self._sleep(0.05)
        raise DeviceError(
            "Bootloader STM32 nie odpowiada.",
            "brak ACK na 0x7F: BOOT0, reset, połączenie TX/RX, VREF",
        )

    def _ack(self, what: str, timeout_s: float = ACK_TIMEOUT_S) -> None:
        answer = self._port.read(1, timeout_s)
        if answer == bytes([ACK]):
            return
        if answer == bytes([NACK]):
            raise DeviceError(f"Bootloader STM32 odrzucił {what} (NACK).", what)
        raise DeviceError(f"Bootloader STM32 nie odpowiedział na {what}.", what)

    def _command(self, code: int, what: str) -> None:
        self._port.write(bytes([code, code ^ 0xFF]))
        self._ack(what)

    def _read_exact(self, size: int, what: str) -> bytes:
        data = self._port.read(size, ACK_TIMEOUT_S + size * 0.001)
        if len(data) != size:
            raise DeviceError(f"Bootloader STM32: niepełna odpowiedź na {what}.", what)
        return data

    # --- commands -----------------------------------------------------------------------

    def get(self) -> tuple[int, bytes]:
        self._command(GET, "GET")
        count = self._read_exact(1, "GET")[0]
        body = self._read_exact(count + 1, "GET")
        self._ack("GET")
        self.version, self.commands = body[0], bytes(body[1:])
        return self.version, self.commands

    def get_id(self) -> int:
        self._command(GET_ID, "GET ID")
        count = self._read_exact(1, "GET ID")[0]
        body = self._read_exact(count + 1, "GET ID")
        self._ack("GET ID")
        return int.from_bytes(body, "big")

    def read(self, address: int, size: int, progress: Callable[[int], None] | None = None) -> bytes:
        out = bytearray()
        while len(out) < size:
            n = min(BLOCK, size - len(out))
            self._command(READ, "READ MEMORY")
            self._port.write(_address(address + len(out)))
            self._ack(f"adres 0x{address + len(out):08X}")
            self._port.write(bytes([n - 1, (n - 1) ^ 0xFF]))
            self._ack("długość odczytu")
            out += self._read_exact(n, "READ MEMORY")
            if progress is not None:
                progress(len(out))
        return bytes(out)

    def write(
        self, address: int, data: bytes, progress: Callable[[int], None] | None = None
    ) -> None:
        done = 0
        while done < len(data):
            block = data[done : done + BLOCK]
            block += b"\xff" * (-len(block) % 4)  # whole words
            self._command(WRITE, "WRITE MEMORY")
            self._port.write(_address(address + done))
            self._ack(f"adres 0x{address + done:08X}")
            frame = bytes([len(block) - 1]) + block
            self._port.write(frame + bytes([checksum(frame)]))
            self._ack(f"zapis 0x{address + done:08X}")
            done += BLOCK
            if progress is not None:
                progress(min(done, len(data)))

    def mass_erase(self) -> None:
        if not self.commands:
            self.get()
        if EXT_ERASE in self.commands:
            self._command(EXT_ERASE, "EXTENDED ERASE")
            self._port.write(b"\xff\xff\x00")
        elif ERASE in self.commands:
            self._command(ERASE, "ERASE")
            self._port.write(b"\xff\x00")
        else:
            raise DeviceError("Bootloader nie ma polecenia kasowania.", self.commands.hex())
        self._ack("kasowanie", ERASE_TIMEOUT_S)

    def go(self, address: int) -> None:
        self._command(GO, "GO")
        self._port.write(_address(address))
        self._ack(f"GO 0x{address:08X}")


def describe(pid: int) -> str:
    return PIDS.get(pid, f"PID 0x{pid:03X}")
