"""BIN and Intel HEX files (own implementation, ADR 0010)."""

from dataclasses import dataclass
from pathlib import Path

from uniprog.errors import ProfileError

FILL = 0xFF


@dataclass(frozen=True)
class Image:
    data: bytes
    base: int = 0


def load(path: Path) -> Image:
    """BIN: data at address 0; HEX and TI-TXT: contiguous image from the lowest address,
    gaps = 0xFF."""
    suffix = path.suffix.lower()
    if suffix in (".hex", ".ihex", ".ihx"):
        return parse_hex(path.read_text(encoding="ascii", errors="replace"), str(path))
    if suffix == ".txt":
        return parse_ti_txt(path.read_text(encoding="ascii", errors="replace"), str(path))
    return Image(path.read_bytes())


def _contiguous(chunks: dict[int, bytes]) -> Image:
    if not chunks:
        return Image(b"")
    base = min(chunks)
    end = max(a + len(d) for a, d in chunks.items())
    image = bytearray([FILL]) * (end - base)
    for address, payload in chunks.items():
        image[address - base : address - base + len(payload)] = payload
    return Image(bytes(image), base)


def parse_ti_txt(text: str, source: str = "") -> Image:
    """TI-TXT (MSP430 toolchains): ``@ADDR`` sections of hex bytes, ``q`` ends the file."""
    chunks: dict[int, bytes] = {}
    address: int | None = None
    data = bytearray()
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        if line[0] in "@qQ":
            if address is not None and data:
                chunks[address] = bytes(data)
            if line[0] != "@":
                break
            try:
                address = int(line[1:], 16)
            except ValueError:
                raise ProfileError(f"Niepoprawny plik TI-TXT (wiersz {number}).", source) from None
            data = bytearray()
            continue
        if address is None:
            raise ProfileError(f"Plik TI-TXT bez adresu sekcji (wiersz {number}).", source)
        try:
            data += bytes(int(item, 16) for item in line.split())
        except ValueError:
            raise ProfileError(f"Niepoprawny plik TI-TXT (wiersz {number}).", source) from None
    else:
        if address is not None and data:
            chunks[address] = bytes(data)
    return _contiguous(chunks)


def parse_hex(text: str, source: str = "") -> Image:
    chunks: dict[int, bytes] = {}
    upper = 0
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        if not line.startswith(":"):
            raise ProfileError(f"Niepoprawny plik HEX (wiersz {number}).", source)
        try:
            record = bytes.fromhex(line[1:])
        except ValueError:
            raise ProfileError(f"Niepoprawny plik HEX (wiersz {number}).", source) from None
        if len(record) < 5 or len(record) != record[0] + 5 or sum(record) & 0xFF:
            raise ProfileError(f"Błąd sumy kontrolnej pliku HEX (wiersz {number}).", source)
        length, address, kind = record[0], int.from_bytes(record[1:3], "big"), record[3]
        payload = record[4 : 4 + length]
        if kind == 0x00:
            chunks[upper + address] = payload
        elif kind == 0x01:
            break
        elif kind == 0x02:
            upper = int.from_bytes(payload, "big") << 4
        elif kind == 0x04:
            upper = int.from_bytes(payload, "big") << 16
    return _contiguous(chunks)


def to_hex(data: bytes, base: int = 0, record_size: int = 16) -> str:
    lines = []
    upper: int | None = None

    def record(kind: int, address: int, payload: bytes) -> str:
        body = bytes([len(payload)]) + address.to_bytes(2, "big") + bytes([kind]) + payload
        return ":" + (body + bytes([(-sum(body)) & 0xFF])).hex().upper()

    for offset in range(0, len(data), record_size):
        address = base + offset
        if address >> 16 != upper:
            upper = address >> 16
            lines.append(record(0x04, 0, upper.to_bytes(2, "big")))
        chunk = data[offset : offset + record_size]
        if (address & 0xFFFF) + len(chunk) > 0x10000:
            split = 0x10000 - (address & 0xFFFF)
            lines.append(record(0x00, address & 0xFFFF, chunk[:split]))
            upper = (address + split) >> 16
            lines.append(record(0x04, 0, upper.to_bytes(2, "big")))
            lines.append(record(0x00, 0, chunk[split:]))
        else:
            lines.append(record(0x00, address & 0xFFFF, chunk))
    lines.append(":00000001FF")
    return "\n".join(lines) + "\n"


def save(path: Path, data: bytes, base: int = 0) -> None:
    if path.suffix.lower() in (".hex", ".ihex", ".ihx"):
        path.write_text(to_hex(data, base), encoding="ascii")
    else:
        path.write_bytes(data)
