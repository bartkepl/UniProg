"""Simulated external tools for tests and the demonstration mode (doc/app/testy.md, 1).

Each module behaves like the real program on the command line: it prints a recorded
transcript and exits with the matching code. ``UNIPROG_FAKE_SCENARIO`` selects the
transcript: ``ok`` (default), ``error``, ``verify-fail``, ``slow``.
"""

import os
import sys
import time


def scenario() -> str:
    return os.environ.get("UNIPROG_FAKE_SCENARIO", "ok")


def emit(lines: list[str], delay: float = 0.0) -> None:
    pause = delay * (20 if scenario() == "slow" else 1)
    for line in lines:
        print(line, flush=True)
        if pause:
            time.sleep(pause)


def argument_after(args: list[str], flag: str) -> str:
    try:
        return args[args.index(flag) + 1]
    except (ValueError, IndexError):
        return ""


def write_file(path: str, size: int) -> None:
    if path:
        with open(path, "wb") as handle:
            handle.write(bytes((i * 7) & 0xFF for i in range(size)))


def run(main: object) -> None:
    assert callable(main)
    sys.exit(main(sys.argv[1:]))
