"""Finding external tools and their versions (doc/app/narzedzia.md, 6.3).

Search order: path given by the user -> version installed by the tool manager ->
PATH. In the demonstration mode the simulated tools (``tools/fakes``) are used.
"""

import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ToolSpec:
    name: str
    """Tool id: "openocd", "openfpgaloader", "flashrom", "esptool"."""
    title: str
    executable: str
    version_args: tuple[str, ...]
    version_pattern: str
    min_version: tuple[int, ...]


OPENOCD = ToolSpec(
    "openocd",
    "OpenOCD",
    "openocd.exe",
    ("--version",),
    r"Open On-Chip Debugger (\d+)\.(\d+)\.(\d+)",
    (0, 12, 0),
)
OPENFPGALOADER = ToolSpec(
    "openfpgaloader",
    "openFPGALoader",
    "openFPGALoader.exe",
    ("--Version",),
    r"openFPGALoader v?(\d+)\.(\d+)\.(\d+)",
    (1, 0, 0),
)
FLASHROM = ToolSpec(
    "flashrom",
    "flashrom",
    "flashrom.exe",
    ("--version",),
    r"flashrom v?(\d+)\.(\d+)\.(\d+)",
    (1, 4, 0),
)
ESPTOOL = ToolSpec(
    "esptool",
    "esptool",
    "esptool.exe",
    ("version",),
    r"esptool(?:\.py)? v(\d+)\.(\d+)\.(\d+)",
    (5, 0, 0),
)
TOOLS: dict[str, ToolSpec] = {t.name: t for t in (OPENOCD, OPENFPGALOADER, FLASHROM, ESPTOOL)}


@dataclass(frozen=True)
class ToolInfo:
    spec: ToolSpec
    command: tuple[str, ...]
    """Program and fixed leading arguments."""
    version: tuple[int, ...] | None
    source: str
    """"user", "manager", "path" or "sim"."""

    @property
    def version_text(self) -> str:
        return ".".join(map(str, self.version)) if self.version else "?"

    @property
    def version_ok(self) -> bool:
        return self.version is not None and self.version >= self.spec.min_version


def parse_version(spec: ToolSpec, output: str) -> tuple[int, ...] | None:
    match = re.search(spec.version_pattern, output)
    return tuple(int(g) for g in match.groups()) if match else None


def probe_version(spec: ToolSpec, command: tuple[str, ...]) -> tuple[int, ...] | None:
    try:
        done = subprocess.run(
            [*command, *spec.version_args],
            capture_output=True,
            timeout=10,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    text = (done.stdout + done.stderr).decode("utf-8", errors="replace")
    return parse_version(spec, text)


def fake_command(name: str) -> tuple[str, ...]:
    """Command running a simulated tool (``tools/fakes``)."""
    if getattr(sys, "frozen", False):
        return (sys.executable, "--fake-tool", name)
    return (sys.executable, "-m", f"uniprog.tools.fakes.{name}")


def _manager_candidates(spec: ToolSpec) -> list[Path]:
    """Active version installed by the tool manager (tools.toml)."""
    from uniprog.tools import manager  # manager imports this module

    executable = manager.active_executable(spec.name)
    return [executable] if executable is not None else []


def find_tool(name: str, user_path: str = "", simulated: bool = False) -> ToolInfo | None:
    spec = TOOLS[name]
    if simulated:
        command = fake_command(name)
        return ToolInfo(spec, command, probe_version(spec, command), "sim")
    candidates: list[tuple[Path, str]] = []
    if user_path:
        candidates.append((Path(user_path), "user"))
    candidates += [(p, "manager") for p in _manager_candidates(spec)]
    on_path = shutil.which(spec.executable) or shutil.which(spec.executable.removesuffix(".exe"))
    if on_path:
        candidates.append((Path(on_path), "path"))
    for path, source in candidates:
        if path.is_file():
            command = (str(path),)
            return ToolInfo(spec, command, probe_version(spec, command), source)
    return None
