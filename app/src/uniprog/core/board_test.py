"""Board test: steps of doc/uniprog.md chapter 18 items 3-6 (WF-06, TS-03).

Each step sets a control state, tells the user what to connect and measure, and
checks the comparator inputs automatically. Results are evaluated here and saved
as JSON next to the program log; the GUI only presents the steps.

Measurement points (doc/uniprog.md chapters 7-10): SN74LXC1T45 DBV pin 5 = DIR,
SN74CBTLV3257 pin 1 = S, TCA9617A pin 5 = EN, 2N7002 pin 1 = gate.
"""

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path

from uniprog.hw import pins

HIGH_3V3 = (3.0, 3.45)
LOW = (0.0, 0.3)


@dataclass(frozen=True)
class Measurement:
    id: str
    label: str
    low: float
    high: float

    def accepts(self, value: float) -> bool:
        return self.low <= value <= self.high

    @property
    def expected(self) -> str:
        return f"{self.low:.2f}\u2013{self.high:.2f} V"


@dataclass(frozen=True)
class Step:
    id: str
    group: str
    title: str
    instruction: str
    value: int
    outputs: int = pins.CONTROL_OUT
    inputs: tuple[tuple[int, int], ...] = ()
    """(mask, expected level) checked automatically on the live control word."""
    measurements: tuple[Measurement, ...] = ()
    confirm: str = ""
    """Yes/no question for observations (LED)."""
    expect_refused: bool = False
    """The program must refuse the state (interlock check)."""


INPUT_NAMES = {pins.VREF_OK: "VREF_OK", pins.I2C_VCC_OK: "I2C_VCC_OK", pins.MP_TDO: "MP_TDO"}

NO_TARGET = "Kable Tag-Connect i kabel I2C odłączone, nic nie jest podłączone do J1, J2, J4."
SUPPLY = (
    "Zasilacz laboratoryjny z ograniczeniem prądu ≤ 20 mA; masa zasilacza do GND programatora "
    "(J1.5, J2.3 lub J4.4)."
)


def _m(id_: str, label: str, limits: tuple[float, float]) -> Measurement:
    return Measurement(id_, label, limits[0], limits[1])


def _line_steps() -> list[Step]:
    d = pins.DEFAULT
    group = "Linie sterujące bez targetu"
    no_inputs = ((pins.VREF_OK, 0), (pins.I2C_VCC_OK, 0))
    return [
        Step(
            "A1",
            group,
            "Stan domyślny",
            f"{NO_TARGET} Program ustawia stan domyślny (JTAG/SPI, I2C wyłączone).",
            d,
            inputs=no_inputs,
            measurements=(
                _m("U7.5", "U7 pin 5 (DIR, DIO_DIR)", HIGH_3V3),
                _m("U12.5", "U12 pin 5 (DIR, J1P3_DIR)", HIGH_3V3),
                _m("U10.5", "U10 pin 5 (DIR, RST10_DIR)", LOW),
                _m("U5.1", "U5 pin 1 (S, MODE_SWD)", LOW),
                _m("IC1.5", "IC1 pin 5 (EN, I2C_EN)", LOW),
            ),
            confirm="Świeci tylko LED PWR; ACT, TARGET i I2C PWR zgaszone",
        ),
        Step(
            "A2",
            group,
            "LED ACT",
            "Program włącza LED_ACT (ACBUS3).",
            d | pins.LED_ACT,
            inputs=no_inputs,
            confirm="LED ACT (D1, żółta) świeci",
        ),
        Step(
            "A3",
            group,
            "MODE_SWD = 1",
            "Program przełącza mux na SWD (ACBUS0).",
            d | pins.MODE_SWD,
            measurements=(_m("U5.1", "U5 pin 1 (S)", HIGH_3V3),),
        ),
        Step(
            "A4",
            group,
            "DIO_DIR = 0",
            "Program ustawia U7 jako wejście (ADBUS4).",
            d & ~pins.DIO_DIR,
            measurements=(_m("U7.5", "U7 pin 5 (DIR)", LOW),),
        ),
        Step(
            "A5",
            group,
            "J1P3_DIR = 0",
            "Program ustawia U12 jako wejście (ADBUS5).",
            d & ~pins.J1P3_DIR,
            measurements=(_m("U12.5", "U12 pin 5 (DIR)", LOW),),
        ),
        Step(
            "A6",
            group,
            "RST10_DIR = 1",
            "Program aktywuje reset na złączu 10-pin (ADBUS6).",
            d | pins.RST10_DIR,
            measurements=(_m("U10.5", "U10 pin 5 (DIR)", HIGH_3V3),),
        ),
        Step(
            "A7",
            group,
            "AUX_DIR = 1",
            "Program ustawia U11 jako wyjście (ACBUS2).",
            d | pins.AUX_DIR,
            measurements=(_m("U11.5", "U11 pin 5 (DIR)", HIGH_3V3),),
        ),
        Step(
            "A8",
            group,
            "I2C_EN = 1",
            "Program włącza bufor I2C (ADBUS7).",
            d | pins.I2C_EN,
            inputs=no_inputs,
            measurements=(_m("IC1.5", "IC1 pin 5 (EN)", HIGH_3V3),),
        ),
        Step(
            "A9",
            group,
            "I2C_WP_LO = 1",
            "Program wymusza WP = 0 przez Q3 (ACBUS7).",
            d | pins.I2C_WP_LO,
            measurements=(
                _m("Q3.1", "Q3 pin 1 (bramka)", HIGH_3V3),
                _m("J4.7", "J4 pin 7 (WP)", (0.0, 0.1)),
            ),
        ),
        Step(
            "A10",
            group,
            "I2C_PWR_EN = 1",
            "Program włącza zasilanie pamięci z programatora (Q2 → Q1). J4 bez obciążenia.",
            d | pins.I2C_PWR_EN,
            inputs=((pins.VREF_OK, 0), (pins.I2C_VCC_OK, 1)),
            measurements=(_m("J4.8", "J4 pin 8 (I2C_VCC)", (2.8, 3.25)),),
            confirm="LED I2C PWR (D5, pomarańczowa) świeci",
        ),
    ]


def _detection_steps() -> list[Step]:
    d = pins.DEFAULT
    group = "Detekcja napięć"
    return [
        Step(
            "B1",
            group,
            "Próg VREF_OK",
            f"{SUPPLY} Zasilacz na J1.1 (VREF). Zwiększać napięcie od 0 V i zapisać wartość, "
            "przy której wskaźnik VREF_OK zmienia się na 1, następnie ustawić 1,2 V.",
            d,
            inputs=((pins.VREF_OK, 1),),
            measurements=(_m("VTH_VREF", "napięcie przełączenia VREF_OK", (0.75, 1.0)),),
            confirm="LED TARGET (D7) świeci przy 1,2 V",
        ),
        Step(
            "B2",
            group,
            "Próg I2C_VCC_OK",
            f"{SUPPLY} Zasilacz przełożony z VREF na J4.8 (I2C VCC), VREF odłączony. "
            "Zwiększać napięcie od 0 V i zapisać wartość, przy której I2C_VCC_OK zmienia "
            "się na 1, następnie ustawić 1,8 V.",
            d,
            inputs=((pins.VREF_OK, 0), (pins.I2C_VCC_OK, 1)),
            measurements=(_m("VTH_I2C", "napięcie przełączenia I2C_VCC_OK", (0.45, 0.70)),),
            confirm="LED I2C PWR zgaszona (pamięć zasilana z zewnątrz)",
        ),
        Step(
            "B3",
            group,
            "Blokada BL-3",
            "Zasilacz nadal na J4.8 (1,8 V). Program próbuje włączyć zasilanie pamięci z "
            "programatora — musi odmówić.",
            d | pins.I2C_PWR_EN,
            inputs=((pins.I2C_VCC_OK, 1),),
            expect_refused=True,
        ),
    ]


def _translator_steps() -> list[Step]:
    d = pins.DEFAULT
    group = "Translatory"
    driven = pins.MP_TCK | pins.MP_TDI | pins.MP_TMS
    steps: list[Step] = []
    for volts in (1.2, 1.8, 3.3, 5.0):
        name = f"{volts:.1f}".replace(".", ",")
        high = (round(volts * 0.9, 2), round(volts * 1.02 + 0.05, 2))
        tag = name.replace(",", "")
        steps.append(
            Step(
                f"C{tag}H",
                group,
                f"VREF = {name} V, stan wysoki",
                f"{SUPPLY} Zasilacz {name} V na J1.1 (VREF), J4 odłączone. Program steruje "
                "TCK, TDI i TMS stanem wysokim; U7 i U12 jako wyjścia.",
                d | driven,
                pins.TEST_OUTPUTS,
                ((pins.VREF_OK, 1),),
                (
                    _m(f"J1.6@{tag}", "J1 pin 6 (TGT_CLK)", high),
                    _m(f"J1.2@{tag}", "J1 pin 2 (TGT_DIO)", high),
                    _m(f"J1.3@{tag}", "J1 pin 3 (TGT_P3)", high),
                    _m(f"J2.8@{tag}", "J2 pin 8 (TGT_TDI)", high),
                ),
            )
        )
        steps.append(
            Step(
                f"C{tag}L",
                group,
                f"VREF = {name} V, stan niski",
                f"Zasilacz {name} V na J1.1. Program steruje TCK, TDI i TMS stanem niskim.",
                d,
                pins.TEST_OUTPUTS,
                ((pins.VREF_OK, 1),),
                (
                    _m(f"J1.6L@{tag}", "J1 pin 6 (TGT_CLK)", (0.0, 0.15)),
                    _m(f"J1.2L@{tag}", "J1 pin 2 (TGT_DIO)", (0.0, 0.15)),
                    _m(f"J1.3L@{tag}", "J1 pin 3 (TGT_P3)", (0.0, 0.15)),
                    _m(f"J2.8L@{tag}", "J2 pin 8 (TGT_TDI)", (0.0, 0.15)),
                ),
            )
        )
    steps += [
        Step(
            "C33Z",
            group,
            "Hi-Z przy DIR = L",
            "Zasilacz 3,3 V na J1.1. Program steruje TMS i TDI stanem wysokim, ale U7 i U12 "
            "są wejściami (DIO_DIR = 0, J1P3_DIR = 0). Pomiar z rezystorem 10 kΩ między "
            "mierzonym pinem a GND — linia nie może być sterowana.",
            (d | driven) & ~(pins.DIO_DIR | pins.J1P3_DIR),
            pins.TEST_OUTPUTS,
            ((pins.VREF_OK, 1),),
            (
                _m("J1.2Z", "J1 pin 2 (TGT_DIO) z 10 kΩ do GND", (0.0, 0.1)),
                _m("J1.3Z", "J1 pin 3 (TGT_P3) z 10 kΩ do GND", (0.0, 0.1)),
            ),
        ),
        Step(
            "C33T1",
            group,
            "TDO: stan spoczynkowy",
            "Zasilacz 3,3 V na J1.1, J1.4 (TDO) wolny. Pull-up R58 daje stan wysoki na wejściu "
            "MP_TDO (U8 → mux ch2 → ADBUS2).",
            d,
            inputs=((pins.VREF_OK, 1), (pins.MP_TDO, 1)),
        ),
        Step(
            "C33T0",
            group,
            "TDO: stan niski",
            "Zasilacz 3,3 V na J1.1, J1.4 (TDO) zwarty do GND (J1.5).",
            d,
            inputs=((pins.VREF_OK, 1), (pins.MP_TDO, 0)),
        ),
        Step(
            "D0",
            group,
            "VREF = 0 V",
            "Zasilacz odłączony od J1.1. Program steruje TCK, TDI i TMS stanem wysokim — "
            "translatory bez VCCB muszą być w Hi-Z.",
            d | driven,
            pins.TEST_OUTPUTS,
            ((pins.VREF_OK, 0),),
            (
                _m("J1.6Z", "J1 pin 6 (TGT_CLK)", (0.0, 0.1)),
                _m("J1.2Z0", "J1 pin 2 (TGT_DIO)", (0.0, 0.1)),
                _m("J2.8Z", "J2 pin 8 (TGT_TDI)", (0.0, 0.1)),
            ),
        ),
    ]
    return steps


def _r59_steps() -> list[Step]:
    """R59 (ADR 0015): without VREF, MP_TDO follows MP_TDI (hw/variant.py)."""
    d = pins.DEFAULT
    group = "R59 (UART)"
    note = (
        "Tylko płytka z R59 (ADR 0015); płytkę bez R59 pominąć. "
        f"{NO_TARGET} Program steruje MP_TDI, odczyt MP_TDO przez R59, TDO_A, mux ch2 i R9."
    )
    return [
        Step(
            "E1",
            group,
            "R59: MP_TDI = 0",
            note,
            d,
            pins.TEST_OUTPUTS,
            ((pins.VREF_OK, 0), (pins.MP_TDO, 0)),
        ),
        Step(
            "E2",
            group,
            "R59: MP_TDI = 1",
            note,
            d | pins.MP_TDI,
            pins.TEST_OUTPUTS,
            ((pins.VREF_OK, 0), (pins.MP_TDO, 1)),
        ),
    ]


STEPS: tuple[Step, ...] = tuple(
    _line_steps() + _detection_steps() + _translator_steps() + _r59_steps()
)


class Verdict(Enum):
    PENDING = "\u2013"
    OK = "OK"
    FAIL = "BŁĄD"
    SKIPPED = "pominięty"


@dataclass
class StepResult:
    step_id: str
    measured: dict[str, float] = field(default_factory=dict)
    inputs: dict[str, int] = field(default_factory=dict)
    """Live input levels captured when the user accepted the step."""
    confirmed: bool | None = None
    refused: bool | None = None
    skipped: bool = False
    note: str = ""


def check_inputs(step: Step, control_word: int) -> dict[str, bool]:
    """Expected input levels against the live control word, by line name."""
    return {
        INPUT_NAMES[mask]: bool(control_word & mask) == bool(level) for mask, level in step.inputs
    }


def evaluate(step: Step, result: StepResult) -> Verdict:
    if result.skipped:
        return Verdict.SKIPPED
    for measurement in step.measurements:
        value = result.measured.get(measurement.id)
        if value is None:
            return Verdict.PENDING
        if not measurement.accepts(value):
            return Verdict.FAIL
    if step.confirm and result.confirmed is None:
        return Verdict.PENDING
    if step.confirm and not result.confirmed:
        return Verdict.FAIL
    if step.expect_refused and not result.refused:
        return Verdict.FAIL if result.refused is not None else Verdict.PENDING
    for mask, level in step.inputs:
        name = INPUT_NAMES[mask]
        if name not in result.inputs:
            return Verdict.PENDING
        if result.inputs[name] != level:
            return Verdict.FAIL
    return Verdict.OK


def summary(results: dict[str, StepResult]) -> dict[str, int]:
    counts = {v.value: 0 for v in Verdict}
    for step in STEPS:
        result = results.get(step.id, StepResult(step.id))
        counts[evaluate(step, result).value] += 1
    return counts


def report_text(serial: str, results: dict[str, StepResult]) -> str:
    """Plain-text protocol for the log and the diagnostic report."""
    lines = [f"Test płytki — programator {serial}"]
    for step in STEPS:
        result = results.get(step.id, StepResult(step.id))
        verdict = evaluate(step, result)
        lines.append(f"{step.id:6} {verdict.value:9} {step.title}")
        for measurement in step.measurements:
            value = result.measured.get(measurement.id)
            shown = "\u2013" if value is None else f"{value:.3f} V"
            lines.append(
                f"         {measurement.label}: {shown} (oczekiwane {measurement.expected})"
            )
        if result.note:
            lines.append(f"         uwagi: {result.note}")
    counts = summary(results)
    lines.append("Podsumowanie: " + ", ".join(f"{k}: {v}" for k, v in counts.items() if v))
    return "\n".join(lines)


def save(folder: Path, serial: str, results: dict[str, StepResult]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = folder / f"board-test-{serial.replace(' ', '_').replace(':', '-')}-{stamp}.json"
    payload = {
        "serial": serial,
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "steps": [
            {
                **asdict(results.get(s.id, StepResult(s.id))),
                "verdict": evaluate(s, results.get(s.id, StepResult(s.id))).value,
            }
            for s in STEPS
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return path
