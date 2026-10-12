"""Running external tools (doc/app/narzedzia.md, chapter 1)."""

import queue
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_TIMEOUT_S = 300.0
TERMINATE_GRACE_S = 3.0


@dataclass
class ProcessResult:
    returncode: int | None
    lines: list[str] = field(default_factory=list)
    cancelled: bool = False
    timed_out: bool = False


def _creation_flags() -> int:
    if sys.platform == "win32":
        return subprocess.CREATE_NO_WINDOW
    return 0


def run_process(
    command: Sequence[str],
    on_line: Callable[[str], None],
    cancelled: Callable[[], bool] = lambda: False,
    timeout_s: float = DEFAULT_TIMEOUT_S,
    cwd: Path | None = None,
) -> ProcessResult:
    """Run ``command`` and pass every output line (stdout and stderr merged) to ``on_line``.

    The call returns when the process ends, is cancelled or exceeds the timeout; a
    cancelled or timed-out process is terminated and killed after a grace period.
    """
    process = subprocess.Popen(
        list(command),
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=_creation_flags(),
    )
    assert process.stdout is not None
    lines: queue.Queue[str | None] = queue.Queue()

    def reader() -> None:
        assert process.stdout is not None
        for raw in iter(process.stdout.readline, b""):
            lines.put(raw.decode("utf-8", errors="replace").rstrip("\r\n"))
        lines.put(None)

    thread = threading.Thread(target=reader, name="tool-output", daemon=True)
    thread.start()
    result = ProcessResult(returncode=None)
    deadline = time.monotonic() + timeout_s
    finished_output = False
    while not finished_output:
        try:
            line = lines.get(timeout=0.05)
        except queue.Empty:
            line = ""
            if cancelled():
                result.cancelled = True
                break
            if time.monotonic() > deadline:
                result.timed_out = True
                break
            continue
        if line is None:
            finished_output = True
            break
        result.lines.append(line)
        on_line(line)
    if not finished_output:
        _stop(process)
    result.returncode = process.wait()
    thread.join(timeout=1.0)
    # Lines that arrived while stopping.
    while True:
        try:
            line = lines.get_nowait()
        except queue.Empty:
            break
        if line is not None:
            result.lines.append(line)
            on_line(line)
    process.stdout.close()
    return result


def _stop(process: "subprocess.Popen[bytes]") -> None:
    process.terminate()
    try:
        process.wait(timeout=TERMINATE_GRACE_S)
    except subprocess.TimeoutExpired:
        process.kill()
