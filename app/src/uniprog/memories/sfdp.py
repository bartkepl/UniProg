"""SFDP basic flash parameter table parser (JESD216, doc/app/pamieci.md 2.1)."""

import struct
from dataclasses import dataclass, field


@dataclass(frozen=True)
class SfdpInfo:
    size: int
    """Bytes."""
    erase_types: list[tuple[int, int]] = field(default_factory=list)
    """(size in bytes, opcode), smallest first."""
    addr4_supported: bool = False
    addr4_only: bool = False


def parse(data: bytes) -> SfdpInfo | None:
    """Parse header + basic table; None when the data is not a valid SFDP area."""
    if len(data) < 16 or data[:4] != b"SFDP":
        return None
    headers = data[6] + 1
    for index in range(headers):
        offset = 8 + index * 8
        if offset + 8 > len(data):
            return None
        param = data[offset : offset + 8]
        table_id = param[0] | (param[7] << 8)
        dwords = param[3]
        pointer = int.from_bytes(param[4:7], "little")
        if table_id != 0xFF00 or dwords < 2:
            continue
        table = data[pointer : pointer + 4 * dwords]
        if len(table) < 8:
            return None
        values = struct.unpack(f"<{len(table) // 4}I", table[: len(table) // 4 * 4])
        dw1, dw2 = values[0], values[1]
        bits = 1 << (dw2 & 0x7FFFFFFF) if dw2 & 0x80000000 else dw2 + 1
        address_mode = (dw1 >> 17) & 0x3
        erase: list[tuple[int, int]] = []
        if len(values) >= 9:
            for word in (values[7], values[8]):
                for half in (word & 0xFFFF, word >> 16):
                    exponent, opcode = half & 0xFF, half >> 8
                    if exponent:
                        erase.append((1 << exponent, opcode))
        if not erase and (dw1 & 0x3) == 0x1:
            erase.append((4096, (dw1 >> 8) & 0xFF))
        return SfdpInfo(
            size=bits // 8,
            erase_types=sorted(erase),
            addr4_supported=address_mode in (1, 2),
            addr4_only=address_mode == 2,
        )
    return None
