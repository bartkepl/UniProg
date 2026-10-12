"""Data comparison: difference ranges for verification and the hex view (WF-55)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Difference:
    start: int
    end: int
    """Exclusive end address."""

    @property
    def length(self) -> int:
        return self.end - self.start


def differences(actual: bytes, expected: bytes, base: int = 0) -> list[Difference]:
    """Ranges where the data differ; a length mismatch counts as a difference."""
    ranges: list[Difference] = []
    length = max(len(actual), len(expected))
    start: int | None = None
    for i in range(length):
        same = i < len(actual) and i < len(expected) and actual[i] == expected[i]
        if not same and start is None:
            start = i
        elif same and start is not None:
            ranges.append(Difference(base + start, base + i))
            start = None
    if start is not None:
        ranges.append(Difference(base + start, base + length))
    return ranges


def count_bytes(ranges: list[Difference]) -> int:
    return sum(r.length for r in ranges)
