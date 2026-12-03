"""Serial (production) mode, WF-80 (ADR 0009: a loop over the same jobs).

Cycle: wait for VREF (target attached) -> run the operations of the sequence one after
another -> result OK / error -> wait for VREF to disappear (target removed) -> next
board. VREF must stay stable for ``settle_s`` before a change is accepted, so contact
bounce while placing the probe does not start a run. Each board gets an entry in the
serial log (JSON Lines). The runner has no Qt dependency: the caller feeds it line
states, job results and clock ticks.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from uniprog.storage import joblog

SETTLE_S = 0.5
"""VREF stable time before attaching or removing a board counts."""


class Phase(Enum):
    STOPPED = "stopped"
    WAIT_TARGET = "wait_target"
    RUNNING = "running"
    WAIT_REMOVAL = "wait_removal"


@dataclass(frozen=True)
class SerialStep:
    """One operation of the sequence; ``start`` submits it and returns False when the
    device refuses (busy, not ready)."""

    title: str
    start: Callable[[], bool]


@dataclass
class BoardResult:
    number: int
    ok: bool
    message: str
    duration_s: float


@dataclass
class SerialStats:
    ok: int = 0
    failed: int = 0
    results: list[BoardResult] = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.ok + self.failed


class SerialRunner:
    def __init__(
        self,
        steps: list[SerialStep],
        on_change: Callable[["SerialRunner"], None],
        log_path: Path | None = None,
        record: dict[str, Any] | None = None,
        clock: Callable[[], float] = time.monotonic,
        settle_s: float = SETTLE_S,
    ) -> None:
        if not steps:
            raise ValueError("serial mode needs at least one operation")
        self.steps = steps
        self._on_change = on_change
        self._log_path = log_path
        self._record = record or {}
        self._clock = clock
        self._settle_s = settle_s
        self.phase = Phase.STOPPED
        self.stats = SerialStats()
        self.vref = False
        self._vref_since = clock()
        self.index = 0
        """Index of the running step."""
        self.message = ""
        self._started_at = 0.0
        self._stop_requested = False

    # --- control ----------------------------------------------------------------------

    def start(self, vref: bool) -> None:
        """Begin with the current VREF state; a board already attached is not
        programmed until it is removed (no run on a board of unknown history)."""
        self.vref = vref
        self._vref_since = self._clock()
        self._stop_requested = False
        self.message = ""
        self._set(Phase.WAIT_REMOVAL if vref else Phase.WAIT_TARGET)

    def stop(self) -> None:
        """Stop now when idle; while running, after the current board."""
        if self.phase is Phase.RUNNING:
            self._stop_requested = True
            self._notify()
            return
        self._set(Phase.STOPPED)

    @property
    def stopping(self) -> bool:
        return self._stop_requested

    # --- inputs -----------------------------------------------------------------------

    def lines(self, vref: bool) -> None:
        if vref != self.vref:
            self.vref = vref
            self._vref_since = self._clock()
        self.tick()

    def tick(self) -> None:
        stable = self._clock() - self._vref_since >= self._settle_s
        if self.phase is Phase.WAIT_TARGET and self.vref and stable:
            self._begin_board()
        elif self.phase is Phase.WAIT_REMOVAL and not self.vref and stable:
            self._set(Phase.WAIT_TARGET)

    def job_finished(self, ok: bool, message: str = "") -> None:
        if self.phase is not Phase.RUNNING:
            return
        if not ok:
            self._end_board(False, f"{self.steps[self.index].title}: {message}")
            return
        self.index += 1
        if self.index >= len(self.steps):
            self._end_board(True, "")
        else:
            self._start_step()

    # --- cycle ------------------------------------------------------------------------

    def _begin_board(self) -> None:
        self.index = 0
        self.message = ""
        self._started_at = self._clock()
        self._set(Phase.RUNNING)
        self._start_step()

    def _start_step(self) -> None:
        step = self.steps[self.index]
        self._notify()
        if not step.start():
            self._end_board(False, f"{step.title}: programator odrzucił operację")

    def _end_board(self, ok: bool, message: str) -> None:
        number = self.stats.total + 1
        duration = self._clock() - self._started_at
        result = BoardResult(number, ok, message, duration)
        self.stats.results.append(result)
        if ok:
            self.stats.ok += 1
        else:
            self.stats.failed += 1
        self.message = message
        joblog.append(
            {
                **self._record,
                "serial_mode": True,
                "board": number,
                "result": "ok" if ok else "error",
                "message": message,
                "duration_s": round(duration, 2),
                "operations": [s.title for s in self.steps],
            },
            self._log_path,
        )
        if self._stop_requested:
            self._stop_requested = False
            self._set(Phase.STOPPED)
            return
        self._vref_since = self._clock()
        self._set(Phase.WAIT_REMOVAL)

    def _set(self, phase: Phase) -> None:
        self.phase = phase
        self._notify()

    def _notify(self) -> None:
        self._on_change(self)


def serial_log_file() -> Path:
    from uniprog.storage import paths

    return paths.logs_dir() / "serial.jsonl"
