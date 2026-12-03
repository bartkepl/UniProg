"""Jobs and steps (doc/app/architektura.md, chapter 5).

A job is a list of steps run in the device thread. The device service owns the
programmer and guarantees the default GPIO state after every job; steps only do
their work and report progress and log lines through the context.
"""

import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

from uniprog.core.interlocks import Requirements
from uniprog.errors import CancelledError
from uniprog.hw.board import ControlPort, I2cBus, SpiBus
from uniprog.hw.uart import FORMAT_8N1, LineFormat

if TYPE_CHECKING:
    from uniprog.core.uart_entry import UartLink


class JobContext:
    def __init__(
        self,
        serial: str,
        progress: Callable[[float, str], None],
        log: Callable[[str, str, str], None],
        cancelled: Callable[[], bool],
        workdir: Path,
    ) -> None:
        self.serial = serial
        self._progress = progress
        self._log = log
        self.cancelled = cancelled
        self.workdir = workdir
        self.results: dict[str, Any] = {}
        """Values passed between steps and to the job log (e.g. file SHA-256)."""
        self.control: ControlPort | None = None
        """Control lines of the bus session (jobs with ``bus``)."""
        self.i2c: I2cBus | None = None
        self.spi: SpiBus | None = None
        self.uart: UartLink | None = None
        """UART port with reset/AUX control (jobs with ``bus="uart"``)."""

    def progress(self, fraction: float, text: str = "") -> None:
        self._progress(max(0.0, min(1.0, fraction)), text)

    def log(self, text: str, source: str = "uniprog", level: str = "info") -> None:
        self._log(source, text, level)


class Step(Protocol):
    title: str
    weight: float
    """Share of the job progress bar."""

    def run(self, ctx: JobContext) -> None:
        """Do the work; raise UniprogError on failure."""
        ...


@dataclass
class Job:
    title: str
    steps: list[Step]
    requires: Requirements = field(default_factory=Requirements)
    uses_tool: bool = False
    """True: the device is released for an external tool while the job runs."""
    bus: str = ""
    """"i2c", "spi" or "uart": the job runs in a bus session instead of the GPIO session."""
    bus_hz: float = 100e3
    """Bus clock; baud rate for "uart"."""
    uart_line: LineFormat = FORMAT_8N1
    uart_software: bool = False
    """UART over the software transport (board without R59, ADR 0016)."""
    log_record: dict[str, Any] = field(default_factory=dict)
    """Fields of the operation log entry (profile, operation, file, ...)."""


@dataclass
class JobResult:
    ok: bool
    cancelled: bool
    message: str
    duration_s: float
    results: dict[str, Any] = field(default_factory=dict)


class ScaledContext(JobContext):
    """Maps the progress of one step onto its share of the whole job."""

    def __init__(self, parent: JobContext, start: float, span: float, title: str) -> None:
        super().__init__(
            parent.serial, parent._progress, parent._log, parent.cancelled, parent.workdir
        )
        self.results = parent.results
        self.control = parent.control
        self.i2c = parent.i2c
        self.spi = parent.spi
        self.uart = parent.uart
        self._start = start
        self._span = span
        self._title = title

    def progress(self, fraction: float, text: str = "") -> None:
        fraction = max(0.0, min(1.0, fraction))
        super().progress(self._start + self._span * fraction, text or self._title)


def run_steps(job: Job, ctx: JobContext) -> None:
    total = sum(step.weight for step in job.steps) or 1.0
    done = 0.0
    for step in job.steps:
        if ctx.cancelled():
            raise CancelledError()
        span = step.weight / total
        scaled = ScaledContext(ctx, done, span, step.title)
        scaled.progress(0.0)
        step.run(scaled)
        done += span
        ctx.progress(done, step.title)


def new_workdir() -> Path:
    return Path(tempfile.mkdtemp(prefix="uniprog-job-"))
