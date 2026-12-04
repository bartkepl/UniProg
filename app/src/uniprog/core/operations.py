"""Job factory: profile + selection + operation -> Job (doc/app/architektura.md, 5).

Covers the external-tool engines (OpenOCD, openFPGALoader); the built-in SPI and
I2C engines are built in ``core/memory_ops.py``.
"""

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from uniprog.core import interlocks
from uniprog.core.jobs import Job, JobContext, Step
from uniprog.errors import CancelledError, ProfileError, ToolError, VerifyError
from uniprog.targets.connectors import Interface
from uniprog.targets.model import Family, Profile
from uniprog.tools import esptool, flashrom, fpga, openocd, stm32_options
from uniprog.tools.locate import ToolInfo
from uniprog.tools.process import run_process

ToolResolver = Callable[[str], ToolInfo | None]

FILE_OPERATIONS = {"program", "verify", "load-sram", "program-flash"}
"""Operations reading a user file."""
OUTPUT_OPERATIONS = {"read"}
"""Operations writing a user file (optional for the memory engines: hex view)."""
DESTRUCTIVE = {"erase", "rdp-unlock", "program-flash", "unprotect"}
"""Operations that need a confirmation in the GUI."""

ENGINE_TOOL = {"openocd": "openocd", "openfpgaloader": "openfpgaloader", "flashrom": "flashrom"}
MEMORY_ENGINES = {"i2c-builtin", "spi-builtin"}
UART_ENGINES = {"stm32-uart", "esptool", "updi", "msp430-bsl"}

OPERATION_TITLES = {
    "identify": "Identyfikacja",
    "program": "Zapis",
    "verify": "Weryfikacja",
    "erase": "Kasowanie",
    "read": "Odczyt",
    "reset": "Reset",
    "rdp-unlock": "Zdjęcie zabezpieczenia odczytu (RDP)",
    "option-bytes": "Odczyt option bytes",
    "option-bytes-write": "Zapis option bytes",
    "load-sram": "Ładowanie SRAM",
    "program-flash": "Zapis flash konfiguracyjnego",
    "scan": "Skanowanie magistrali I2C",
    "unprotect": "Zdjęcie ochrony bloków",
}


@dataclass
class OperationRequest:
    profile: Profile
    family: Family | None
    connector: str
    engine: str
    operation: str
    file: Path | None = None
    address: int | None = None
    speed_khz: int | None = None
    verify: bool = True
    target_cfg: Path | None = None
    """User OpenOCD target file when the family has no ``target_cfg``."""
    preset: str = ""
    i2c_address: int = 0x50
    allow_power: bool = True
    """I2C: the programmer may supply the memory when J4.8 has no voltage (BL-5)."""
    host_reset: bool = False
    """SPI on the 10-pin connector: hold the host in reset (pin 10, WF-42)."""
    option_state: stm32_options.OptionState | None = None
    """Option bytes read before the write (``option-bytes-write``, WF-23)."""
    option_value: int | None = None
    boot0: int | None = None
    """AUX (TC2050 pin 7) level held for the whole operation; None: not driven (WF-22)."""
    jtagsel: bool = False
    """Gowin: JTAGSEL_N held low through AUX with the cable ``uniprog`` (WF-31)."""
    baudrate: int | None = None
    """UART engines: baud rate; None: profile default."""
    entry: bool = True
    """UART engines on the 10-pin connector: run the profile entry sequence (reset, AUX)."""
    uart_software: bool = False
    """UART over the software transport (board without R59); set from the board variant."""


def parse_address(text: str) -> int | None:
    """Address field: empty -> None, "0x..." or decimal."""
    text = text.strip().replace("_", "")
    if not text:
        return None
    try:
        value = int(text, 0)
    except ValueError:
        raise ProfileError(f"Niepoprawny adres: {text}.") from None
    if value < 0 or value > 0xFFFFFFFF:
        raise ProfileError(f"Adres poza zakresem 32 bitów: {text}.")
    return value


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


class CheckInputStep:
    """Validates the input file (WF-21) and stores its SHA-256 for the log (WF-61)."""

    title = "Sprawdzenie pliku"
    weight = 0.05

    def __init__(self, path: Path, needs_address: bool, address: int | None) -> None:
        self.path = path
        self.needs_address = needs_address
        self.address = address

    def run(self, ctx: JobContext) -> None:
        if not self.path.is_file():
            raise ProfileError(f"Nie znaleziono pliku: {self.path}")
        if self.needs_address and self.address is None:
            raise ProfileError("Plik BIN wymaga adresu bazowego (np. 0x08000000).", str(self.path))
        digest = sha256(self.path)
        ctx.results["sha256"] = digest
        ctx.log(f"Plik {self.path.name}, SHA-256 {digest}")


class ToolStep:
    """Runs an external tool and maps its output to progress and the result."""

    weight = 1.0

    def __init__(
        self,
        title: str,
        tool: str,
        resolve: ToolResolver,
        arguments: Callable[[JobContext], list[str]],
        parser: openocd.OpenOcdParser
        | fpga.FpgaParser
        | flashrom.FlashromParser
        | esptool.EsptoolParser,
    ) -> None:
        self.title = title
        self.tool = tool
        self.resolve = resolve
        self.arguments = arguments
        self.parser = parser

    def run(self, ctx: JobContext) -> None:
        info = self.resolve(self.tool)
        if info is None:
            raise ToolError(
                f"Nie znaleziono programu {self.tool}. Zainstaluj go albo wskaż jego "
                "położenie w menu Narzędzia."
            )
        if not info.version_ok:
            ctx.log(
                f"{info.spec.title} {info.version_text}: wymagana wersja "
                f"{'.'.join(map(str, info.spec.min_version))} lub nowsza.",
                level="warning",
            )
        command = [*info.command, *self.arguments(ctx)]
        ctx.log(" ".join(command), level="debug")

        def on_line(line: str) -> None:
            if not line.strip():
                return
            ctx.log(line, source=info.spec.title)
            value = self.parser.feed(line)
            if value is not None:
                ctx.progress(value)

        result = run_process(command, on_line, ctx.cancelled, cwd=ctx.workdir)
        if result.cancelled:
            raise CancelledError()
        if result.timed_out:
            raise ToolError(f"{info.spec.title}: przekroczony czas operacji.")
        ctx.results["info"] = list(self.parser.info)
        if isinstance(self.parser, openocd.OpenOcdParser):
            ctx.results["option_lines"] = list(self.parser.options)
        if isinstance(self.parser, openocd.OpenOcdParser) and self.parser.verify_failed:
            raise VerifyError("Weryfikacja nie powiodła się: dane różnią się od pliku.", 0)
        if isinstance(self.parser, openocd.OpenOcdParser) and self.parser.failure():
            # OpenOCD exits with 0 after init even when the core could not be examined
            raise ToolError(self.parser.failure())
        if result.returncode != 0:
            reason = self.parser.error or f"kod wyjścia {result.returncode}"
            raise ToolError(f"{info.spec.title}: {reason}")
        ctx.progress(1.0)


class OptionBytesStep:
    """Option state from the OpenOCD output; after a write — comparison (WF-23)."""

    title = "Option bytes"
    weight = 0.02

    def __init__(
        self,
        driver: str,
        register: int | None,
        before: stm32_options.OptionState | None = None,
        requested: int | None = None,
    ) -> None:
        self.driver = driver
        self.register = register
        self.before = before
        self.requested = requested

    def run(self, ctx: JobContext) -> None:
        state = stm32_options.parse(self.driver, ctx.results.get("option_lines", []), self.register)
        if self.before is not None and self.requested is not None:
            problem = stm32_options.verify(self.before, self.requested, state)
            if problem:
                raise VerifyError(problem, 0)
            ctx.log(f"Option bytes zapisane i zgodne z odczytem: 0x{self.requested:08X}")
        elif state is None:
            raise ToolError("Brak odczytu option bytes w wyjściu OpenOCD.")
        ctx.results["options"] = state


def _openocd_target(request: OperationRequest) -> str:
    family = request.family.params if request.family else {}
    target = str(family.get("target_cfg", ""))
    if target:
        return target
    if request.target_cfg is not None:
        return str(request.target_cfg)
    return ""


def build_job(request: OperationRequest, resolve: ToolResolver) -> Job:
    profile = request.profile
    operation = request.operation
    allowed = operation in profile.operations or (
        operation == "option-bytes-write" and "option-bytes" in profile.operations
    )
    if not allowed:
        raise ProfileError(f"Profil {profile.name} nie obsługuje operacji {operation}.")
    if request.engine in UART_ENGINES:
        from uniprog.core.uart_ops import build_uart_job

        return build_uart_job(request, resolve)
    if request.engine in MEMORY_ENGINES:
        from uniprog.core.memory_ops import build_memory_job

        return build_memory_job(request)
    tool = ENGINE_TOOL.get(request.engine)
    if tool is None:
        raise ProfileError(f"Silnik {request.engine} będzie dostępny w kolejnej wersji programu.")
    family = request.family.params if request.family else {}
    title = OPERATION_TITLES.get(operation, operation)
    steps: list[Step] = []

    if operation in FILE_OPERATIONS:
        if request.file is None:
            raise ProfileError("Wybierz plik.")
        is_bin = request.file.suffix.lower() == ".bin"
        needs_address = tool == "openocd" and is_bin
        steps.append(CheckInputStep(request.file, needs_address, request.address))
    if operation in OUTPUT_OPERATIONS and request.file is None:
        raise ProfileError("Wybierz plik docelowy odczytu.")

    if request.boot0 is not None and (
        profile.aux != "boot0" or request.connector != "tc2050" or tool != "openocd"
    ):
        raise ProfileError("BOOT0 przez AUX wymaga profilu z BOOT0 i złącza TC2050.")
    if request.jtagsel and (
        profile.aux != "jtagsel" or request.connector != "tc2050" or tool != "openfpgaloader"
    ):
        raise ProfileError("JTAGSEL_N przez AUX wymaga profilu Gowin i złącza TC2050.")

    if tool == "openocd":
        if not openocd.supports(operation, family):
            raise ProfileError(f"Rodzina nie obsługuje operacji: {title}.")
        interface = profile.interface
        target = _openocd_target(request)
        if not target and operation != "identify":
            raise ProfileError("Wskaż plik konfiguracji celu OpenOCD.")
        address = (
            request.address if (request.file and request.file.suffix.lower() == ".bin") else None
        )
        driver = str(family.get("flash_driver", ""))
        if operation == "option-bytes-write":
            state, value = request.option_state, request.option_value
            if state is None or value is None:
                raise ProfileError("Najpierw odczytaj option bytes.")
            reason = stm32_options.refusal(state, value)
            if reason:
                raise ProfileError(reason)
            tcl = stm32_options.write_commands(state, value)
        elif target:
            tcl = openocd.commands(operation, family, request.file, address)
        else:
            tcl = "init; scan_chain; shutdown"

        def openocd_args(ctx: JobContext) -> list[str]:
            config = ctx.workdir / "uniprog-adapter.cfg"
            config.write_text(
                openocd.adapter_config(
                    interface, ctx.serial, request.speed_khz, boot0=request.boot0
                ),
                encoding="utf-8",
            )
            args = ["-f", str(config)]
            if target:
                args += ["-f", target]
            return [*args, "-c", tcl]

        steps.append(ToolStep(title, tool, resolve, openocd_args, openocd.OpenOcdParser()))
        if operation == "option-bytes":
            register = stm32_options.read_register(driver, family)
            steps.append(OptionBytesStep(driver, register))
        elif operation == "option-bytes-write":
            before = request.option_state
            assert before is not None
            steps.append(OptionBytesStep(driver, before.register, before, request.option_value))
    elif tool == "flashrom":
        if request.host_reset and (request.connector != "tc2050" or not profile.host_reset):
            raise ProfileError("Reset hosta jest dostępny tylko dla SPI na złączu TC2050.")
        chip = str(request.family.params.get("flashrom_chip", "")) if request.family else ""

        def flashrom_args(ctx: JobContext) -> list[str]:
            return flashrom.arguments(
                operation,
                ctx.serial,
                request.file,
                request.speed_khz,
                request.verify,
                request.host_reset,
                chip,
            )

        steps.append(ToolStep(title, tool, resolve, flashrom_args, flashrom.FlashromParser()))
    else:
        freq = request.speed_khz * 1000 if request.speed_khz else None

        def fpga_args(ctx: JobContext) -> list[str]:
            cable = fpga.CABLE_UNIPROG if request.jtagsel else fpga.CABLE_V1
            return fpga.arguments(
                operation, ctx.serial, request.file, freq, request.verify, cable=cable
            )

        steps.append(ToolStep(title, tool, resolve, fpga_args, fpga.FpgaParser()))

    record = {
        "preset": request.preset,
        "profile": profile.id,
        "family": request.family.id if request.family else "",
        "connector": request.connector,
        "operation": operation,
        "file": request.file.name if request.file else "",
    }
    if operation == "option-bytes-write" and request.option_value is not None:
        record["options"] = f"0x{request.option_value:08X}"
    return Job(
        title=title,
        steps=steps,
        requires=interlocks.requirements_for(Interface(profile.interface)),
        uses_tool=True,
        log_record=record,
    )
