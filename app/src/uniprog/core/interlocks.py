"""Safety interlocks (doc/app/sprzet.md, chapter 5).

BL-1...BL-5 are checked right before an operation on a fresh GPIO read.
"""

from dataclasses import dataclass
from enum import Enum

from uniprog.errors import InterlockError
from uniprog.hw import pins
from uniprog.targets.connectors import Interface


class Vref(Enum):
    REQUIRED = "required"
    FORBIDDEN = "forbidden"
    ANY = "any"


@dataclass(frozen=True)
class Requirements:
    vref: Vref = Vref.ANY


MSG_NO_VREF = (
    "Brak napięcia VREF z płytki targetu. Sprawdź, czy płytka jest zasilona "
    "i czy kabel Tag-Connect jest dociśnięty."
)
MSG_VREF_PRESENT = (
    "Wykryto napięcie VREF na złączu Tag-Connect. Odłącz kabel Tag-Connect "
    "przed pracą z pamięcią I2C."
)


def requirements_for(interface: Interface) -> Requirements:
    if interface is Interface.I2C:
        return Requirements(vref=Vref.FORBIDDEN)  # BL-2
    return Requirements(vref=Vref.REQUIRED)  # BL-1


def check(requirements: Requirements, control_word: int) -> None:
    """Raise InterlockError when the measured lines violate the requirements."""
    vref_ok = bool(control_word & pins.VREF_OK)
    if requirements.vref is Vref.REQUIRED and not vref_ok:
        raise InterlockError(MSG_NO_VREF, "BL-1")
    if requirements.vref is Vref.FORBIDDEN and vref_ok:
        raise InterlockError(MSG_VREF_PRESENT, "BL-2")


def blocking_reason(requirements: Requirements, control_word: int | None) -> str:
    """Reason shown on a disabled button, or "" when the operation is allowed."""
    if control_word is None:
        return ""
    try:
        check(requirements, control_word)
    except InterlockError as exc:
        return exc.message
    return ""


MSG_TARGET_SUPPLIES_I2C = (
    "Na J4.8 jest napięcie z płytki targetu: zasilanie pamięci z programatora "
    "nie zostanie włączone."
)


def test_state_refusal(value: int, control_word: int) -> str:
    """Board test: reason to refuse a control state, "" when it may be written.

    The test writes arbitrary states, so the interlocks that protect the target apply
    to every write: BL-2 (I2C buffer with a Tag-Connect cable attached) and BL-3
    (programmer supply on J4.8 while the target supplies it)."""
    if value & pins.I2C_EN and control_word & pins.VREF_OK:
        return MSG_VREF_PRESENT
    switching_on = value & pins.I2C_PWR_EN and not control_word & pins.I2C_PWR_EN
    if switching_on and control_word & pins.I2C_VCC_OK:
        return MSG_TARGET_SUPPLIES_I2C
    return ""
