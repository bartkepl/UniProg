"""UART transports of the programmer (ADR 0015, ADR 0016)."""

from dataclasses import dataclass

PARITIES = ("N", "E", "O")


@dataclass(frozen=True)
class LineFormat:
    """Character frame: 8 data bits, ``parity`` "N" / "E" / "O", 1 or 2 stop bits.

    8N1 serves terminals and ESP ROM, 8E1 the STM32 bootloader (AN3155), 8E2 AVR UPDI.
    """

    parity: str = "N"
    stop_bits: int = 1

    def __post_init__(self) -> None:
        if self.parity not in PARITIES or self.stop_bits not in (1, 2):
            raise ValueError(f"unsupported UART format 8{self.parity}{self.stop_bits}")

    @property
    def bits(self) -> int:
        """Bit times per character including start and stop bits."""
        return 1 + 8 + (self.parity != "N") + self.stop_bits

    def parity_bit(self, byte: int) -> int:
        ones = bin(byte).count("1") & 1
        return ones if self.parity == "E" else ones ^ 1

    def __str__(self) -> str:
        return f"8{self.parity}{self.stop_bits}"


FORMAT_8N1 = LineFormat()


def parse_format(text: str) -> LineFormat:
    """ "8N1", "8E1", "8E2", "8O1" -> LineFormat."""
    if len(text) != 3 or text[0] != "8" or not text[2].isdigit():
        raise ValueError(f"unsupported UART format {text}")
    return LineFormat(text[1], int(text[2]))
