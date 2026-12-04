"""MSP430 FRAM bootloader (BSL) over the programmer UART (ADR 0016, step U-5).

Source: TI SLAU550 "MSP430 FRAM Devices Bootloader (BSL)": UART 9600 bit/s 8E1 (3.1.1),
packet ``0x80 NL NH <core command> CKL CKH`` with CRC-CCITT over the core command
(4.1.1), acknowledgment byte (table 4-6), core response ``0x3A`` data / ``0x3B`` message
(4.1.4) and core commands (table 4-9).

Password: the 32 bytes of the interrupt vector table 0xFFE0-0xFFFF. A wrong password
starts a mass erase (4.1.5.2), so the driver sends a password only when it is known: all
0xFF after its own mass erase, or the vectors of the file the device should contain.
"""

import time
from collections.abc import Callable
from typing import Protocol

from uniprog.errors import DeviceError
from uniprog.hw.uart import LineFormat

LINE = LineFormat("E", 1)
BAUD = 9600
HEADER = 0x80
ACK = 0x00
DATA_RESPONSE, MESSAGE_RESPONSE = 0x3A, 0x3B

RX_DATA, RX_PASSWORD, MASS_ERASE, CRC_CHECK = 0x10, 0x11, 0x15, 0x16
LOAD_PC, TX_DATA, TX_VERSION = 0x17, 0x18, 0x19

VECTORS = 0xFFE0
PASSWORD_SIZE = 32
BLANK_PASSWORD = b"\xff" * PASSWORD_SIZE
BLOCK = 240
"""Data bytes per RX/TX command; one response packet for TX (buffer 260 B, 4.1.5.6)."""

ACK_ERRORS = {
    0x51: "nagłówek niepoprawny",
    0x52: "błąd sumy kontrolnej",
    0x53: "pakiet pusty",
    0x54: "pakiet za duży dla bufora",
    0x55: "nieznany błąd",
    0x56: "nieznana prędkość",
    0x57: "błąd rozmiaru pakietu",
}
MESSAGES = {
    0x01: "błąd kontroli zapisu",
    0x04: "BSL zablokowany (brak hasła)",
    0x05: "błędne hasło",
    0x07: "nieznane polecenie",
}
LOCKED, WRONG_PASSWORD, UNKNOWN_COMMAND = 0x04, 0x05, 0x07

TIMEOUT_S = 0.5
CHAR_S = 11 / BAUD


class Port(Protocol):
    def write(self, data: bytes) -> None: ...

    def read(self, size: int, timeout_s: float) -> bytes: ...

    def purge(self) -> None: ...


def crc16(data: bytes, crc: int = 0xFFFF) -> int:
    """CRC-CCITT, polynomial 0x1021, initial value 0xFFFF (SLAU550 4.1.1)."""
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return crc


def packet(core: bytes) -> bytes:
    return (
        bytes([HEADER]) + len(core).to_bytes(2, "little") + core + crc16(core).to_bytes(2, "little")
    )


def _address(address: int) -> bytes:
    return address.to_bytes(3, "little")


class BslMessageError(DeviceError):
    def __init__(self, code: int) -> None:
        super().__init__(
            f"BSL MSP430: {MESSAGES.get(code, f'komunikat 0x{code:02X}')}.", f"0x{code:02X}"
        )
        self.code = code


class Msp430Bsl:
    def __init__(self, port: Port, sleep: Callable[[float], None] = time.sleep) -> None:
        self._port = port
        self._sleep = sleep
        self.unlocked = False

    # --- packets ------------------------------------------------------------------------

    def _read(self, size: int) -> bytes:
        data = self._port.read(size, TIMEOUT_S + size * CHAR_S)
        if len(data) != size:
            raise DeviceError(
                "BSL MSP430 nie odpowiada — sprawdź wejście do BSL (TEST/RST), TX/RX i VREF.",
                f"{len(data)}/{size} B",
            )
        return data

    def command(self, core: bytes, response: bool = True) -> bytes:
        """Send a core command; returns the core response (empty without one)."""
        self._port.purge()
        self._port.write(packet(core))
        ack = self._read(1)[0]
        if ack != ACK:
            raise DeviceError(
                f"BSL MSP430: {ACK_ERRORS.get(ack, f'potwierdzenie 0x{ack:02X}')}.", hex(ack)
            )
        if not response:
            return b""
        head = self._read(3)
        if head[0] != HEADER:
            raise DeviceError("BSL MSP430: niepoprawny nagłówek odpowiedzi.", head.hex())
        length = int.from_bytes(head[1:3], "little")
        body = self._read(length + 2)
        core_response, crc = body[:length], int.from_bytes(body[length:], "little")
        if crc16(core_response) != crc:
            raise DeviceError("BSL MSP430: błąd sumy kontrolnej odpowiedzi.", body.hex())
        return core_response

    def _message(self, core: bytes) -> None:
        answer = self.command(core)
        if len(answer) != 2 or answer[0] != MESSAGE_RESPONSE:
            raise DeviceError("BSL MSP430: nieoczekiwana odpowiedź.", answer.hex())
        if answer[1] != 0:
            raise BslMessageError(answer[1])

    def _data(self, core: bytes) -> bytes:
        answer = self.command(core)
        if answer[:1] == bytes([MESSAGE_RESPONSE]) and len(answer) == 2:
            raise BslMessageError(answer[1])
        if answer[:1] != bytes([DATA_RESPONSE]):
            raise DeviceError("BSL MSP430: nieoczekiwana odpowiedź.", answer.hex())
        return answer[1:]

    # --- commands -----------------------------------------------------------------------

    def probe(self) -> bytes | None:
        """TX BSL Version without a password: the version when the BSL is open, None when
        it answers "locked" (no erase risk: the command is only refused)."""
        try:
            return self._data(bytes([TX_VERSION]))
        except BslMessageError as error:
            if error.code in (LOCKED, UNKNOWN_COMMAND):
                return None
            raise

    def password(self, password: bytes) -> None:
        """Unlock. A wrong password erases the device (FR5xx/FR6xx send no response)."""
        assert len(password) == PASSWORD_SIZE
        self._message(bytes([RX_PASSWORD]) + password)
        self.unlocked = True

    def mass_erase(self) -> None:
        """FR2xx/FR4xx answer with a message, FR5xx/FR6xx restart without a response."""
        self._port.purge()
        self._port.write(packet(bytes([MASS_ERASE])))
        self._port.read(1, TIMEOUT_S)
        answer = self._port.read(7, TIMEOUT_S)
        if len(answer) == 7 and answer[3] == MESSAGE_RESPONSE and answer[4] == UNKNOWN_COMMAND:
            raise BslMessageError(UNKNOWN_COMMAND)
        self.unlocked = False

    def version(self) -> bytes:
        return self._data(bytes([TX_VERSION]))

    def write(
        self, address: int, data: bytes, progress: Callable[[int], None] | None = None
    ) -> None:
        """RX Data Block in pieces; 0xFF pieces are skipped (memory erased before)."""
        for offset in range(0, len(data), BLOCK):
            chunk = data[offset : offset + BLOCK]
            if chunk.count(0xFF) != len(chunk):
                self._message(bytes([RX_DATA]) + _address(address + offset) + chunk)
            if progress is not None:
                progress(offset + len(chunk))

    def read(self, address: int, size: int, progress: Callable[[int], None] | None = None) -> bytes:
        out = bytearray()
        while len(out) < size:
            n = min(BLOCK, size - len(out))
            core = bytes([TX_DATA]) + _address(address + len(out)) + n.to_bytes(2, "little")
            data = self._data(core)
            if len(data) != n:
                raise DeviceError("BSL MSP430: niepełna odpowiedź odczytu.", f"{len(data)}/{n}")
            out += data
            if progress is not None:
                progress(len(out))
        return bytes(out)

    def load_pc(self, address: int) -> None:
        """No acknowledgment: the application takes over (4.1.5.5)."""
        self._port.purge()
        self._port.write(packet(bytes([LOAD_PC]) + _address(address)))
        self._port.read(1, 0.05)  # lets the transport finish sending; nothing is expected


def describe_version(version: bytes) -> str:
    if len(version) < 4:
        return version.hex()
    api = version[2]
    memory = "FRAM" if 0x30 <= api <= 0x3F else ("flash" if api <= 0x0F else "RAM")
    vendor = "TI" if version[0] == 0 else f"0x{version[0]:02X}"
    return f"{'.'.join(f'{b:02X}' for b in version[:4])} ({vendor}, API {memory})"


def password_from(data: bytes, base: int) -> bytes | None:
    """Vectors 0xFFE0-0xFFFF of an image, None when the image does not cover them."""
    start = VECTORS - base
    if start < 0 or start + PASSWORD_SIZE > len(data):
        return None
    return data[start : start + PASSWORD_SIZE]
