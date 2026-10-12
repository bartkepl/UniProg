"""I2C EEPROM 24C01...24CM01 driver (doc/app/pamieci.md, chapter 1)."""

import time
from collections.abc import Callable
from dataclasses import dataclass

from uniprog.errors import CancelledError, NackError, UniprogError, VerifyError
from uniprog.hw.board import I2cBus
from uniprog.memories.compare import count_bytes, differences

Progress = Callable[[float], None]
Cancelled = Callable[[], bool]

READ_CHUNK = 256
WRITE_POLL_S = 0.0005
WRITE_TIMEOUT_S = 0.020
SCAN_RANGE = range(0x08, 0x78)


@dataclass(frozen=True)
class EepromType:
    size: int
    page: int
    addr_bytes: int
    block_bits: int

    @classmethod
    def from_params(cls, params: dict[str, object]) -> "EepromType":
        values = {k: params[k] for k in ("size", "page", "addr_bytes", "block_bits")}
        if not all(isinstance(v, int) for v in values.values()):
            raise UniprogError("Niepełny opis typu pamięci w profilu.")
        return cls(**values)  # type: ignore[arg-type]


def scan(bus: I2cBus) -> list[int]:
    return [address for address in SCAN_RANGE if bus.probe(address)]


class I2cEeprom:
    def __init__(self, bus: I2cBus, kind: EepromType, base: int = 0x50) -> None:
        if not 0x50 <= base <= 0x57:
            raise UniprogError(f"Adres pamięci spoza zakresu 0x50 do 0x57: 0x{base:02X}.")
        self.bus = bus
        self.kind = kind
        self.base = base

    def _split(self, address: int) -> tuple[int, bytes]:
        """Device address (with block bits) and the word address bytes."""
        word_bits = 8 * self.kind.addr_bytes
        block = address >> word_bits
        device = self.base | block
        word = (address & ((1 << word_bits) - 1)).to_bytes(self.kind.addr_bytes, "big")
        return device, word

    def _check_range(self, start: int, length: int) -> None:
        if start < 0 or length < 0 or start + length > self.kind.size:
            raise UniprogError(
                f"Zakres 0x{start:X}+{length} wykracza poza pamięć ({self.kind.size} B)."
            )

    def read(
        self,
        start: int = 0,
        length: int | None = None,
        progress: Progress | None = None,
        cancelled: Cancelled = lambda: False,
    ) -> bytes:
        length = self.kind.size - start if length is None else length
        self._check_range(start, length)
        block_size = 1 << (8 * self.kind.addr_bytes)
        out = bytearray()
        address = start
        while address < start + length:
            if cancelled():
                raise CancelledError()
            chunk = min(READ_CHUNK, start + length - address, block_size - address % block_size)
            device, word = self._split(address)
            out += self.bus.write_read(device, word, chunk)
            address += chunk
            if progress:
                progress((address - start) / max(length, 1))
        return bytes(out)

    def _wait_ready(self, device: int) -> None:
        deadline = time.monotonic() + WRITE_TIMEOUT_S
        while not self.bus.probe(device):
            if time.monotonic() > deadline:
                raise NackError(
                    "Pamięć nie kończy cyklu zapisu (brak ACK po 20 ms). "
                    "Sprawdź zasilanie i linię WP."
                )
            time.sleep(WRITE_POLL_S)

    def write(
        self,
        start: int,
        data: bytes,
        progress: Progress | None = None,
        cancelled: Cancelled = lambda: False,
    ) -> None:
        self._check_range(start, len(data))
        offset = 0
        while offset < len(data):
            if cancelled():
                raise CancelledError()
            address = start + offset
            chunk = min(self.kind.page - address % self.kind.page, len(data) - offset)
            device, word = self._split(address)
            self.bus.write(device, word + data[offset : offset + chunk])
            self._wait_ready(device)
            offset += chunk
            if progress:
                progress(offset / max(len(data), 1))

    def verify(
        self,
        start: int,
        expected: bytes,
        progress: Progress | None = None,
        cancelled: Cancelled = lambda: False,
    ) -> None:
        actual = self.read(start, len(expected), progress, cancelled)
        check_equal(actual, expected, start)

    def erase(self, progress: Progress | None = None, cancelled: Cancelled = lambda: False) -> None:
        self.write(0, b"\xff" * self.kind.size, progress, cancelled)


def check_equal(actual: bytes, expected: bytes, base: int = 0) -> None:
    ranges = differences(actual, expected, base)
    if ranges:
        raise VerifyError(
            f"Weryfikacja nie powiodła się: {count_bytes(ranges)} B różnicy, "
            f"pierwsza pod adresem 0x{ranges[0].start:X}.",
            ranges[0].start,
        )
