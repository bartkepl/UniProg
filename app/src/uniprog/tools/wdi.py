"""WinUSB installation with wdi-simple from libwdi (ADR 0011, ADR 0018).

wdi-simple.exe ships in the ``bin`` folder of the program package (built by the
``wdi-simple`` workflow). It needs administrator rights: the program starts it through
``cmd.exe`` with the "runas" verb (UAC prompt) and redirects its output to a log file,
because the output of an elevated process cannot be read through a pipe.

The driver is installed only for the Uniprog pair (ADR 0014); other FT232H devices keep
their drivers.
"""

import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from uniprog.hw import pins

EXECUTABLE = "wdi-simple.exe"
ENV_OVERRIDE = "UNIPROG_WDI_SIMPLE"
INSTALL_TIMEOUT_S = 300.0
WDI_TIMEOUT_MS = 120_000
"""Wait for pending installations of other devices (wdi-simple ``--timeout``)."""
UAC_CANCELLED = 1223
"""ERROR_CANCELLED: the user declined the UAC prompt."""

ERRORS = {
    -1: "błąd wejścia/wyjścia",
    -2: "nieprawidłowy parametr",
    -3: "brak dostępu",
    -4: "brak urządzenia",
    -5: "nie znaleziono urządzenia",
    -6: "zasób zajęty",
    -7: "przekroczony czas oczekiwania (inna instalacja w toku)",
    -8: "przepełnienie",
    -9: "inna instalacja sterownika w toku",
    -10: "przerwane",
    -11: "brak zasobów",
    -12: "operacja nieobsługiwana",
    -13: "plik już istnieje",
    -14: "anulowane przez użytkownika",
    -15: "brak uprawnień administratora",
    -16: "uruchomienie 32-bitowe w systemie 64-bitowym",
    -17: "błąd składni pliku INF",
    -18: "brak pliku katalogu (CAT)",
    -19: "sterownik niepodpisany — odrzucony przez system",
    -99: "nieokreślony błąd",
}


@dataclass(frozen=True)
class InstallResult:
    ok: bool
    code: int | None
    """wdi-simple exit code as a signed libwdi result; None when it did not run."""
    message: str
    log: str = ""


def _candidates() -> list[Path]:
    paths = []
    override = os.environ.get(ENV_OVERRIDE)
    if override:
        paths.append(Path(override))
    if getattr(sys, "frozen", False):
        paths.append(Path(sys.executable).parent / "bin" / EXECUTABLE)
    paths.append(Path(__file__).resolve().parents[3] / "packaging" / "bin" / EXECUTABLE)
    return paths


def find() -> Path | None:
    """wdi-simple.exe: environment override, package ``bin``, development build folder."""
    return next((p for p in _candidates() if p.is_file()), None)


def arguments(dest: Path) -> list[str]:
    return [
        "--vid",
        f"0x{pins.UNIPROG_VID:04X}",
        "--pid",
        f"0x{pins.UNIPROG_PID:04X}",
        "--type",
        "0",
        "--name",
        pins.PRODUCT_DESCRIPTION,
        "--manufacturer",
        pins.PRODUCT_DESCRIPTION,
        "--inf",
        "uniprog.inf",
        "--dest",
        str(dest),
        "--timeout",
        str(WDI_TIMEOUT_MS),
        "--log",
        "1",
    ]


def signed(code: int) -> int:
    """Windows exit codes are unsigned 32-bit; libwdi results are negative."""
    return code - (1 << 32) if code >= 1 << 31 else code


def describe(code: int) -> str:
    if code == 0:
        return "Sterownik WinUSB zainstalowany."
    return f"Instalacja nie powiodła się: {ERRORS.get(code, 'kod')} ({code})."


def command_line(exe: Path, args: list[str], log: Path) -> str:
    """Parameters of ``cmd.exe /c``: the whole command in outer quotes (cmd /s rules)."""
    inner = subprocess.list2cmdline([str(exe), *args])
    return f'/s /c "{inner} > "{log}" 2>&1"'


Runner = Callable[[str, str, float], int]
"""(program, parameters, timeout) -> exit code; raises OSError with ``winerror``."""


def run_elevated(program: str, parameters: str, timeout_s: float) -> int:
    """ShellExecuteEx with the "runas" verb; waits for the process and returns its code."""
    import ctypes
    from ctypes import wintypes

    class ShellExecuteInfo(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("fMask", ctypes.c_ulong),
            ("hwnd", wintypes.HWND),
            ("lpVerb", wintypes.LPCWSTR),
            ("lpFile", wintypes.LPCWSTR),
            ("lpParameters", wintypes.LPCWSTR),
            ("lpDirectory", wintypes.LPCWSTR),
            ("nShow", ctypes.c_int),
            ("hInstApp", wintypes.HINSTANCE),
            ("lpIDList", ctypes.c_void_p),
            ("lpClass", wintypes.LPCWSTR),
            ("hkeyClass", wintypes.HKEY),
            ("dwHotKey", wintypes.DWORD),
            ("hIconOrMonitor", wintypes.HANDLE),
            ("hProcess", wintypes.HANDLE),
        ]

    see_mask_nocloseprocess = 0x40
    sw_hide = 0
    info = ShellExecuteInfo()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = see_mask_nocloseprocess
    info.lpVerb = "runas"
    info.lpFile = program
    info.lpParameters = parameters
    info.nShow = sw_hide
    shell32 = ctypes.windll.shell32
    kernel32 = ctypes.windll.kernel32
    if not shell32.ShellExecuteExW(ctypes.byref(info)):
        raise ctypes.WinError()
    try:
        wait = kernel32.WaitForSingleObject(info.hProcess, int(timeout_s * 1000))
        if wait != 0:
            raise TimeoutError("wdi-simple")
        code = wintypes.DWORD()
        kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code))
        return int(code.value)
    finally:
        kernel32.CloseHandle(info.hProcess)


def install(
    exe: Path | None = None,
    runner: Runner = run_elevated,
    timeout_s: float = INSTALL_TIMEOUT_S,
) -> InstallResult:
    """Install WinUSB for the Uniprog pair; blocks until wdi-simple ends."""
    exe = exe or find()
    if exe is None:
        return InstallResult(False, None, "Brak programu wdi-simple.exe w instalacji.")
    with tempfile.TemporaryDirectory(prefix="uniprog-wdi-") as tmp:
        work = Path(tmp)
        log = work / "wdi-simple.log"
        parameters = command_line(exe, arguments(work / "driver"), log)
        try:
            code = signed(runner("cmd.exe", parameters, timeout_s))
        except TimeoutError:
            return InstallResult(False, None, "Instalacja trwa zbyt długo — przerwano oczekiwanie.")
        except OSError as exc:
            if getattr(exc, "winerror", None) == UAC_CANCELLED:
                return InstallResult(False, None, "Instalacja anulowana (odmowa uprawnień).")
            return InstallResult(False, None, f"Nie można uruchomić wdi-simple: {exc}")
        text = log.read_text("utf-8", errors="replace") if log.is_file() else ""
    return InstallResult(code == 0, code, describe(code), text)
