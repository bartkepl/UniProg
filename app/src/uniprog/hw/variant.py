"""Board variant: R59 between TDO_A and MP_TDI (ADR 0015, ADR 0016).

Detection without a target: with VREF absent U8 is in Hi-Z, so ``TDO_A`` is loaded only
by R59. With ``MODE_SWD = 0`` mux ch2 connects ``TDO_A`` to ``TDO_MUX`` and R9 leads to
ADBUS2 (``MP_TDO``, input with the FT232H pull-up 40-190 kOhm, DS_FT232H tab. 5.3):

- with R59, ``MP_TDO`` follows ``MP_TDI`` (0 V level: 5.03 kOhm against >= 40 kOhm),
- without R59, ``MP_TDO`` stays high whatever ``MP_TDI`` does.
"""

from enum import Enum
from typing import Protocol

from uniprog.hw import pins

DETECT_PATTERN = (0, 1, 0)
"""MP_TDI levels written during the detection; MP_TDO is read after each one."""


class Variant(Enum):
    """User setting per programmer serial number (settings.toml, [programmers.<SN>])."""

    AUTO = "auto"
    R59 = "r59"
    BASE = "base"


class Detection(Enum):
    R59 = "r59"
    BASE = "base"
    AMBIGUOUS = "ambiguous"
    """MP_TDO neither follows MP_TDI nor stays high (fault or something attached)."""
    NOT_POSSIBLE = "not_possible"
    """VREF present: U8 drives TDO_A, the result would describe the target."""


class TestControl(Protocol):
    """GPIO session control port with selectable outputs (board test port)."""

    def read(self) -> int: ...

    def write(self, value: int, mask: int) -> None: ...

    def set_outputs(self, outputs: int) -> None: ...


def classify(samples: list[int]) -> Detection:
    """MP_TDO levels read after each step of ``DETECT_PATTERN``."""
    if samples == list(DETECT_PATTERN):
        return Detection.R59
    if all(samples):
        return Detection.BASE
    return Detection.AMBIGUOUS


def detect(control: TestControl) -> Detection:
    """Run the detection in an open GPIO session; leaves the DEFAULT state behind."""
    if control.read() & pins.VREF_OK:
        return Detection.NOT_POSSIBLE
    samples: list[int] = []
    try:
        control.write(pins.DEFAULT, pins.CONTROL_OUT)  # MODE_SWD = 0: mux ch2 to TDO_A
        control.set_outputs(pins.CONTROL_OUT | pins.MP_TDI)
        for level in DETECT_PATTERN:
            control.write(pins.MP_TDI if level else 0, pins.MP_TDI)
            samples.append(1 if control.read() & pins.MP_TDO else 0)
    finally:
        control.write(0, pins.MP_TDI)
        control.set_outputs(pins.CONTROL_OUT)
        control.write(pins.DEFAULT, pins.CONTROL_OUT)
    return classify(samples)


def effective(setting: Variant, detected: Detection | None) -> Variant | None:
    """Variant in force: the manual setting, else the last detection; None if unknown."""
    if setting is not Variant.AUTO:
        return setting
    if detected is Detection.R59:
        return Variant.R59
    if detected is Detection.BASE:
        return Variant.BASE
    return None


def mismatch(setting: Variant, detected: Detection | None) -> bool:
    """Manual setting contradicts a definite detection (warning, the setting wins)."""
    if setting is Variant.AUTO or detected not in (Detection.R59, Detection.BASE):
        return False
    return bool(setting.value != detected.value)
