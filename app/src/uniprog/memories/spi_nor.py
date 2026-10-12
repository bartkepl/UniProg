"""SPI NOR flash driver (doc/app/pamieci.md, chapter 2)."""

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from uniprog.errors import CancelledError, UniprogError
from uniprog.hw.board import SpiBus
from uniprog.memories import sfdp
from uniprog.memories.i2c_eeprom import check_equal

Progress = Callable[[float], None]
Cancelled = Callable[[], bool]

PAGE = 256
READ_CHUNK = 64 * 1024
CHIP_ERASE_TIMEOUT_S = 200.0
OP_TIMEOUT_S = 5.0
BP_MASK = 0x3C
"""SR1 block-protect bits BP0..BP3 (BP3/TB depending on the vendor)."""

MANUFACTURERS = {
    0xEF: "Winbond",
    0xC2: "Macronix",
    0xC8: "GigaDevice",
    0x20: "Micron/ST",
    0x01: "Spansion/Infineon",
    0x9D: "ISSI",
    0x1F: "Adesto/Renesas",
    0xBF: "SST/Microchip",
    0x85: "Puya",
    0x68: "Boya",
    0x0B: "XTX",
}


@dataclass(frozen=True)
class FlashInfo:
    jedec: bytes
    size: int
    erase_types: list[tuple[int, int]] = field(default_factory=list)
    addr4: bool = False
    from_sfdp: bool = False

    @property
    def manufacturer(self) -> str:
        return MANUFACTURERS.get(self.jedec[0], f"0x{self.jedec[0]:02X}")

    def describe(self) -> str:
        source = "SFDP" if self.from_sfdp else "JEDEC ID"
        return (
            f"{self.manufacturer}, JEDEC {self.jedec.hex(' ').upper()}, "
            f"{self.size // 1024} KiB (rozmiar z {source})"
        )


class SpiNor:
    def __init__(self, bus: SpiBus) -> None:
        self.bus = bus
        self.info: FlashInfo | None = None

    # --- basic commands -------------------------------------------------------------

    def _status(self) -> int:
        return self.bus.exchange(b"\x05", 1)[0]

    def _wait(self, timeout_s: float, cancelled: Cancelled = lambda: False) -> None:
        deadline = time.monotonic() + timeout_s
        while self._status() & 0x01:
            if time.monotonic() > deadline:
                raise UniprogError("Pamięć nie kończy operacji (bit WIP), przekroczony czas.")
            if cancelled():
                raise CancelledError()
            time.sleep(0.0002)

    def _write_enable(self) -> None:
        self.bus.exchange(b"\x06")
        if not self._status() & 0x02:
            raise UniprogError(
                "Pamięć nie przyjęła polecenia zapisu (WEL = 0). Sprawdź WP# i zasilanie."
            )

    def _addr(self, address: int) -> bytes:
        assert self.info is not None
        return address.to_bytes(4 if self.info.addr4 else 3, "big")

    # --- identification -----------------------------------------------------------

    def identify(self) -> FlashInfo:
        jedec = self.bus.exchange(b"\x9f", 3)
        if jedec in (b"\xff\xff\xff", b"\x00\x00\x00"):
            raise UniprogError(
                "Brak odpowiedzi pamięci SPI (sprawdź VREF, CS#, zasilanie i połączenie)."
            )
        table = sfdp.parse(self.bus.exchange(b"\x5a\x00\x00\x00\x00", 256))
        if table is not None and table.size:
            info = FlashInfo(
                jedec,
                table.size,
                table.erase_types or [(4096, 0x20), (65536, 0xD8)],
                addr4=table.size > 1 << 24,
                from_sfdp=True,
            )
        else:
            exponent = jedec[2]
            if not 10 <= exponent <= 31:
                raise UniprogError(f"Nieznana pojemność pamięci (JEDEC {jedec.hex(' ')}).")
            size = 1 << exponent
            info = FlashInfo(jedec, size, [(4096, 0x20), (65536, 0xD8)], addr4=size > 1 << 24)
        self.info = info
        return info

    def _need_info(self) -> FlashInfo:
        return self.info or self.identify()

    # --- operations ---------------------------------------------------------------

    def read(
        self,
        start: int = 0,
        length: int | None = None,
        progress: Progress | None = None,
        cancelled: Cancelled = lambda: False,
    ) -> bytes:
        info = self._need_info()
        length = info.size - start if length is None else length
        if start < 0 or start + length > info.size:
            raise UniprogError("Zakres odczytu wykracza poza pamięć.")
        opcode = b"\x13" if info.addr4 else b"\x03"
        out = bytearray()
        for offset in range(0, length, READ_CHUNK):
            if cancelled():
                raise CancelledError()
            chunk = min(READ_CHUNK, length - offset)
            out += self.bus.exchange(opcode + self._addr(start + offset), chunk)
            if progress:
                progress((offset + chunk) / max(length, 1))
        return bytes(out)

    def unprotect(self) -> bool:
        """Clear the block-protect bits; returns True when protection was active."""
        status = self._status()
        if not status & BP_MASK:
            return False
        self._write_enable()
        self.bus.exchange(bytes([0x01, status & ~BP_MASK & 0xFF]))
        self._wait(OP_TIMEOUT_S)
        if self._status() & BP_MASK:
            raise UniprogError(
                "Nie udało się zdjąć ochrony bloków (bity BP). Sprawdź WP# — "
                "przy WP# = 0 rejestr statusu może być zablokowany."
            )
        return True

    def erase_chip(
        self, progress: Progress | None = None, cancelled: Cancelled = lambda: False
    ) -> None:
        self._need_info()
        self._write_enable()
        self.bus.exchange(b"\xc7")
        self._wait(CHIP_ERASE_TIMEOUT_S, cancelled)
        if progress:
            progress(1.0)

    def erase_range(
        self,
        start: int,
        length: int,
        progress: Progress | None = None,
        cancelled: Cancelled = lambda: False,
    ) -> None:
        """Erase the blocks covering [start, start + length) with the largest fitting types."""
        info = self._need_info()
        types = sorted(info.erase_types)
        smallest = types[0][0]
        address = start - start % smallest
        end = start + length
        total = max(end - address, 1)
        origin = address
        while address < end:
            if cancelled():
                raise CancelledError()
            fitting = [(s, op) for s, op in types if address % s == 0 and address + s <= end]
            size, opcode = fitting[-1] if fitting else types[0]
            if info.addr4 and opcode in (0x20, 0xD8):
                opcode = 0x21 if opcode == 0x20 else 0xDC
            self._write_enable()
            self.bus.exchange(bytes([opcode]) + self._addr(address))
            self._wait(OP_TIMEOUT_S, cancelled)
            address += size
            if progress:
                progress(min(1.0, (address - origin) / total))

    def program(
        self,
        start: int,
        data: bytes,
        progress: Progress | None = None,
        cancelled: Cancelled = lambda: False,
    ) -> None:
        info = self._need_info()
        if start < 0 or start + len(data) > info.size:
            raise UniprogError("Plik nie mieści się w pamięci.")
        opcode = b"\x12" if info.addr4 else b"\x02"
        offset = 0
        while offset < len(data):
            if cancelled():
                raise CancelledError()
            address = start + offset
            chunk = min(PAGE - address % PAGE, len(data) - offset)
            page = data[offset : offset + chunk]
            if page.count(0xFF) != len(page):
                self._write_enable()
                self.bus.exchange(opcode + self._addr(address) + page)
                self._wait(OP_TIMEOUT_S, cancelled)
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
        check_equal(self.read(start, len(expected), progress, cancelled), expected, start)
