"""STM32 option bytes: OpenOCD output parsing, field maps, write commands (WF-23, ADR 0019).

Command syntax and the meaning of the printed values follow the OpenOCD 0.12.0 flash
drivers (``src/flash/nor/stm32f1x.c``, ``stm32f2x.c``, ``stm32l4x.c``, ``stm32h7x.c``).

The option state is one integer ``value`` per driver:

- ``stm32f1x``: bit 0 WDG_SW, bit 1 nRST_STOP, bit 2 nRST_STDBY (the bits set by the
  ``options_write`` keywords), bits 16-31 user data (``USEROPT``);
- ``stm32f2x``: ``user_options`` of ``options_read`` / ``options_write`` (FLASH_OPTCR
  bits 2-7, and bits of FLASH_OPTCR moved to 8-11 on devices with extra options);
  ``boot_add0`` / ``boot_add1`` kept unchanged when present (STM32F7);
- ``stm32l4x``: FLASH_OPTR at ``option_reg`` (0x20, 0x40 on STM32U5/L5);
- ``stm32h7x``: FLASH_OPTSR — read OPTSR_CUR (0x1C), written through OPTSR_PRG (0x20).

Read protection (RDP) is never written here: its bits are excluded from every write
(``rdp-unlock`` is the only RDP operation, level 2 cannot be set by the program).
"""

import re
from dataclasses import dataclass, field

DRIVERS = ("stm32f1x", "stm32f2x", "stm32l4x", "stm32h7x")
L4_OPTR_DEFAULT = 0x20
H7_OPTSR_CUR = 0x1C
H7_OPTSR_PRG = 0x20


@dataclass(frozen=True)
class OptionField:
    name: str
    mask: int
    description: str

    @property
    def shift(self) -> int:
        return (self.mask & -self.mask).bit_length() - 1

    @property
    def width(self) -> int:
        return (self.mask >> self.shift).bit_length()

    def get(self, value: int) -> int:
        return (value & self.mask) >> self.shift

    def put(self, value: int, field_value: int) -> int:
        return (value & ~self.mask) | ((field_value << self.shift) & self.mask)


F1_FIELDS = (
    OptionField("WDG_SW", 1 << 0, "1 — watchdog programowy, 0 — sprzętowy (stale włączony)"),
    OptionField("nRST_STOP", 1 << 1, "1 — bez resetu przy wejściu w STOP"),
    OptionField("nRST_STDBY", 1 << 2, "1 — bez resetu przy wejściu w STANDBY"),
    OptionField("DATA", 0xFFFF << 16, "bajty użytkownika Data1:Data0"),
)
F2_FIELDS = (
    OptionField("BOR_LEV", 0b11 << 2, "próg BOR: 3 — wyłączony, 2 — poziom 1, 1 — 2, 0 — 3"),
    OptionField("WDG_SW", 1 << 5, "1 — watchdog niezależny programowy (STM32F7: IWDG_SW)"),
    OptionField("nRST_STOP", 1 << 6, "1 — bez resetu przy wejściu w STOP"),
    OptionField("nRST_STDBY", 1 << 7, "1 — bez resetu przy wejściu w STANDBY"),
)
# FLASH_OPTR bit positions: ST CMSIS device headers (stm32l476xx.h, stm32g474xx.h,
# FLASH_OPTR_*_Pos); meanings: RM0351, RM0440.
L4_FIELDS = (
    OptionField("BOR_LEV", 0b111 << 8, "próg BOR 0…4 (RM0351)"),
    OptionField("nRST_STOP", 1 << 12, "1 — bez resetu przy wejściu w STOP"),
    OptionField("nRST_STDBY", 1 << 13, "1 — bez resetu przy wejściu w STANDBY"),
    OptionField("nRST_SHDW", 1 << 14, "1 — bez resetu przy wejściu w SHUTDOWN"),
    OptionField("IWDG_SW", 1 << 16, "1 — IWDG programowy"),
    OptionField("IWDG_STOP", 1 << 17, "1 — IWDG pracuje w STOP"),
    OptionField("IWDG_STDBY", 1 << 18, "1 — IWDG pracuje w STANDBY"),
    OptionField("WWDG_SW", 1 << 19, "1 — WWDG programowy"),
    OptionField("BFB2", 1 << 20, "1 — start z banku 2"),
    OptionField("DUALBANK", 1 << 21, "1 — tryb dwóch banków (układy 256/512 KiB)"),
    OptionField("nBOOT1", 1 << 23, "wybór startu razem z BOOT0"),
    OptionField("SRAM2_PE", 1 << 24, "0 — kontrola parzystości SRAM2 włączona"),
    OptionField("SRAM2_RST", 1 << 25, "0 — SRAM2 kasowana przy resecie systemu"),
)
G4_FIELDS = (
    OptionField("BOR_LEV", 0b111 << 8, "próg BOR 0…4"),
    OptionField("nRST_STOP", 1 << 12, "1 — bez resetu przy wejściu w STOP"),
    OptionField("nRST_STDBY", 1 << 13, "1 — bez resetu przy wejściu w STANDBY"),
    OptionField("nRST_SHDW", 1 << 14, "1 — bez resetu przy wejściu w SHUTDOWN"),
    OptionField("IWDG_SW", 1 << 16, "1 — IWDG programowy"),
    OptionField("IWDG_STOP", 1 << 17, "1 — IWDG pracuje w STOP"),
    OptionField("IWDG_STDBY", 1 << 18, "1 — IWDG pracuje w STANDBY"),
    OptionField("WWDG_SW", 1 << 19, "1 — WWDG programowy"),
    OptionField("BFB2", 1 << 20, "1 — start z banku 2"),
    OptionField("DBANK", 1 << 22, "1 — tryb dwóch banków (układy kategorii 3)"),
    OptionField("nBOOT1", 1 << 23, "wybór startu razem z BOOT0"),
    OptionField("SRAM_PE", 1 << 24, "0 — kontrola parzystości SRAM włączona"),
    OptionField("CCMSRAM_RST", 1 << 25, "0 — CCM SRAM kasowana przy resecie systemu"),
    OptionField("nSWBOOT0", 1 << 26, "0 — BOOT0 z bitu nBOOT0 zamiast z wyprowadzenia"),
    OptionField("nBOOT0", 1 << 27, "stan BOOT0 przy nSWBOOT0 = 0"),
    OptionField(
        "NRST_MODE",
        0b11 << 28,
        "tryb wyprowadzenia NRST (1 — wejście resetu, 2 — GPIO, 3 — wejście/wyjście)",
    ),
    OptionField("IRHEN", 1 << 30, "1 — wewnętrzny reset wyprowadzany na NRST"),
)

DRIVER_FIELDS: dict[str, tuple[OptionField, ...]] = {"stm32f1x": F1_FIELDS, "stm32f2x": F2_FIELDS}
FAMILY_FIELDS: dict[str, tuple[OptionField, ...]] = {"l4": L4_FIELDS, "g4": G4_FIELDS}
"""Field maps of single families; families without a map are edited as a register value."""

RDP_MASK = {"stm32l4x": 0xFF, "stm32h7x": 0xFF << 8}
"""RDP bits of the option register (never written)."""
WRITABLE = {"stm32f1x": 0xFFFF0007, "stm32f2x": 0x0FFC}
"""Bits the write command can change (OpenOCD options_write); others are kept."""


@dataclass
class OptionState:
    driver: str
    value: int
    register: int | None = None
    """Option register offset (stm32l4x, stm32h7x)."""
    boot_addr: tuple[int, int] | None = None
    """STM32F7 boot addresses (stm32f2x), written back unchanged."""
    rdp: str = ""
    lines: list[str] = field(default_factory=list)

    @property
    def width(self) -> int:
        return 16 if self.driver == "stm32f2x" else 32


def fields_for(driver: str, family_id: str) -> tuple[OptionField, ...]:
    return FAMILY_FIELDS.get(family_id) or DRIVER_FIELDS.get(driver, ())


def writable_mask(driver: str) -> int:
    if driver in WRITABLE:
        return WRITABLE[driver]
    return 0xFFFFFFFF & ~RDP_MASK.get(driver, 0)


def read_register(driver: str, family: dict[str, object]) -> int | None:
    if driver == "stm32l4x":
        reg = family.get("option_reg", L4_OPTR_DEFAULT)
        return reg if isinstance(reg, int) else L4_OPTR_DEFAULT
    if driver == "stm32h7x":
        return H7_OPTSR_CUR
    return None


_HEX = r"0x([0-9a-fA-F]+)"
_F2_LINE = re.compile(
    r"user_options " + _HEX + r"(?:, boot_add0 " + _HEX + r", boot_add1 " + _HEX + ")?"
)
_REG_LINE = re.compile(r"Option Register: <" + _HEX + "> = " + _HEX)


def parse(driver: str, lines: list[str], register: int | None = None) -> OptionState | None:
    """Option state from the OpenOCD output of a read; None when nothing was printed.

    After a write the read follows it, so the last printed state is taken.
    """
    state: OptionState | None = None
    if driver == "stm32f1x":
        value = 0
        found = False
        rdp = ""
        for line in lines:
            if m := re.search(r"read protection: (on|off)", line):
                rdp = "włączona (poziom 1)" if m.group(1) == "on" else "wyłączona (poziom 0)"
            elif m := re.search(r"watchdog: (soft|hard)ware", line):
                value = (value & ~1) | (m.group(1) == "soft")
                found = True
            elif m := re.search(r"stop mode: (no )?reset", line):
                value = (value & ~2) | (2 if m.group(1) else 0)
            elif m := re.search(r"standby mode: (no )?reset", line):
                value = (value & ~4) | (4 if m.group(1) else 0)
            elif m := re.search(r"user data = " + _HEX, line):
                value = (value & 0xFFFF) | (int(m.group(1), 16) << 16)
                state = OptionState(driver, value, rdp=rdp, lines=list(lines)) if found else None
        return state
    if driver == "stm32f2x":
        for line in lines:
            if m := _F2_LINE.search(line):
                boot = (int(m.group(2), 16), int(m.group(3), 16)) if m.group(2) else None
                state = OptionState(driver, int(m.group(1), 16), boot_addr=boot, lines=list(lines))
        return state
    if driver in ("stm32l4x", "stm32h7x"):
        for line in lines:
            if m := _REG_LINE.search(line):
                value = int(m.group(2), 16)
                state = OptionState(
                    driver, value, register, rdp=_rdp_text(driver, value), lines=list(lines)
                )
        return state
    return None


def _rdp_text(driver: str, value: int) -> str:
    rdp = (value & RDP_MASK[driver]) >> (8 if driver == "stm32h7x" else 0)
    return {0xAA: "poziom 0", 0xCC: "poziom 2 (nieodwracalny)", 0x55: "poziom 0.5"}.get(
        rdp, "poziom 1"
    )


def is_option_line(line: str) -> bool:
    return bool(
        re.search(
            r"(Option Register:|user_options|option byte register|read protection:|watchdog:"
            r"|stop mode:|standby mode:|user data =|write protection register)",
            line,
        )
    )


@dataclass(frozen=True)
class Change:
    name: str
    old: int
    new: int


def changes(state: OptionState, value: int, fields: tuple[OptionField, ...]) -> list[Change]:
    """Changed fields (or the whole register for drivers without a map)."""
    diff = (state.value ^ value) & writable_mask(state.driver)
    if not diff:
        return []
    named = [Change(f.name, f.get(state.value), f.get(value)) for f in fields if diff & f.mask]
    rest = diff & ~sum((f.mask for f in fields), 0)
    if rest:
        named.append(Change(f"bity 0x{rest:08X}", state.value & rest, value & rest))
    return named


def refusal(state: OptionState, value: int) -> str:
    """Reason to refuse a write; empty when allowed."""
    if state.driver not in DRIVERS:
        return f"Sterownik {state.driver} nie obsługuje zapisu option bytes."
    if (state.value ^ value) & ~writable_mask(state.driver) & ((1 << state.width) - 1):
        return (
            "Zmiana bitów spoza pól zapisywalnych (RDP zmienia wyłącznie operacja „Zdejmij RDP”)."
        )
    if not (state.value ^ value) & writable_mask(state.driver):
        return "Brak zmian względem odczytu."
    return ""


def write_commands(state: OptionState, value: int) -> str:
    """Tcl for ``-c``: write, then read back in the same session (verification)."""
    driver = state.driver
    if driver == "stm32f1x":
        words = [
            "SWWDG" if value & 1 else "HWWDG",
            "NORSTSTOP" if value & 2 else "RSTSTOP",
            "NORSTSTNDBY" if value & 4 else "RSTSTNDBY",
            f"USEROPT 0x{value >> 16:04x}",
        ]
        # The option byte register (OBR) is reloaded by a system reset.
        return (
            f"init; reset halt; stm32f1x options_write 0 {' '.join(words)}; "
            "reset halt; stm32f1x options_read 0; reset run; shutdown"
        )
    if driver == "stm32f2x":
        boot = f" 0x{state.boot_addr[0]:04x} 0x{state.boot_addr[1]:04x}" if state.boot_addr else ""
        return (
            f"init; reset halt; stm32f2x options_write 0 0x{value:03x}{boot}; "
            "stm32f2x options_read 0; reset run; shutdown"
        )
    mask = (state.value ^ value) & writable_mask(driver)
    if driver == "stm32l4x":
        reg = state.register if state.register is not None else L4_OPTR_DEFAULT
        return (
            f"init; reset halt; stm32l4x option_write 0 0x{reg:02x} 0x{value:08x} 0x{mask:08x}; "
            f"stm32l4x option_read 0 0x{reg:02x}; reset run; shutdown"
        )
    if driver == "stm32h7x":
        return (
            f"init; reset halt; stm32h7x option_write 0 0x{H7_OPTSR_PRG:02x} 0x{value:08x} "
            f"0x{mask:08x}; stm32h7x option_read 0 0x{H7_OPTSR_CUR:02x}; reset run; shutdown"
        )
    raise ValueError(f"option bytes not supported by flash driver {driver!r}")


def verify(state: OptionState, requested: int, after: OptionState | None) -> str:
    """Empty when the read after the write shows the requested writable bits."""
    if after is None:
        return "Brak odczytu option bytes po zapisie."
    mask = writable_mask(state.driver)
    if (after.value ^ requested) & mask:
        return (
            f"Odczyt po zapisie 0x{after.value:08X} różni się od żądanej wartości "
            f"0x{requested:08X} (bity 0x{(after.value ^ requested) & mask:08X}); nowe "
            "ustawienia mogą wymagać resetu lub odłączenia zasilania układu."
        )
    return ""
