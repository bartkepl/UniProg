"""Jobs of the UART engines (ADR 0016, steps U-3, U-4): STM32 bootloader (AN3155) and
esptool over the RFC 2217 bridge.

The job runs in a UART session (``Job.bus = "uart"``); reset and AUX for the entry
sequence come from the UART link (``core/uart_entry.py``), available on the 10-pin
connector only. On the 6-pin connector the user starts the bootloader by hand.
"""

from collections.abc import Callable
from typing import TYPE_CHECKING

from uniprog.core import interlocks
from uniprog.core.jobs import Job, JobContext, Step
from uniprog.core.memory_ops import LoadImageStep, _phase, _save_output
from uniprog.core.uart import baud_refusal
from uniprog.core.uart_bridge import Rfc2217Bridge
from uniprog.core.uart_entry import SEQUENCES
from uniprog.errors import CancelledError, DeviceError, ProfileError, UniprogError, VerifyError
from uniprog.hw.uart import parse_format
from uniprog.memories.stm32_boot import BLOCK, Stm32Bootloader, describe
from uniprog.tools import esptool

if TYPE_CHECKING:
    from uniprog.core.operations import OperationRequest, ToolResolver

STM32_OPERATIONS = {"identify", "program", "verify", "erase", "read", "reset"}
ESPTOOL_OPERATIONS = STM32_OPERATIONS
DEFAULT_FLASH_BASE = 0x08000000


def lines_available(request: "OperationRequest") -> bool:
    """Reset and AUX reach the target: 10-pin connector and a profile entry sequence."""
    return request.connector == "tc2050" and bool(request.profile.entry)


class BridgeToolStep:
    """esptool with the RFC 2217 bridge on a free port for the time of the step."""

    weight = 1.0

    def __init__(self, request: "OperationRequest", resolve: "ToolResolver") -> None:
        self.request = request
        self.resolve = resolve
        self.title = request.operation

    def run(self, ctx: JobContext) -> None:
        from uniprog.core.operations import ToolStep

        link = ctx.uart
        assert link is not None
        request = self.request
        bridge = Rfc2217Bridge(link)
        bridge.start()
        reset_lines = lines_available(request) and request.entry
        transport = "programowy" if link.software else "sprzętowy"
        ctx.log(
            f"Most RFC 2217: {esptool.port_url(bridge.port)} (UART {transport}; "
            + ("RTS → reset, DTR → GPIO0)." if reset_lines else "bez linii sterujących).")
        )
        baud = request.baudrate or request.profile.baud

        def args(_ctx: JobContext) -> list[str]:
            return esptool.arguments(
                request.operation,
                bridge.port,
                baud,
                request.file,
                request.address or 0,
                reset_lines,
            )

        step = ToolStep(self.title, "esptool", self.resolve, args, esptool.EsptoolParser())
        try:
            step.run(ctx)
        finally:
            bridge.stop()
        if bridge.error is not None:
            raise bridge.error


class Stm32UartStep:
    weight = 1.0

    def __init__(self, request: "OperationRequest") -> None:
        self.request = request
        self.title = request.operation

    def _check_cancel(self, ctx: JobContext) -> None:
        if ctx.cancelled():
            raise CancelledError()

    def run(self, ctx: JobContext) -> None:
        link = ctx.uart
        assert link is not None
        request = self.request
        profile = request.profile
        params = request.family.params if request.family else {}
        base = int(params.get("flash_base", DEFAULT_FLASH_BASE))
        lines = lines_available(request) and request.entry
        operation = request.operation
        if operation == "reset" and lines:
            link.enter(SEQUENCES["reset"])
            ctx.log("Reset targetu (pin 10), BOOT0 niesterowany — start aplikacji.")
            return
        if lines:
            link.enter(SEQUENCES[profile.entry])
            ctx.log("Wejście do bootloadera: reset (pin 10) przy BOOT0 = 1 (AUX, pin 7).")
        transport = "programowy" if link.software else "sprzętowy"
        ctx.log(f"UART {link.baudrate} bit/s, {link.line}, transport {transport}.")
        boot = Stm32Bootloader(link.port)
        boot.connect()
        version, _ = boot.get()
        pid = boot.get_id()
        ctx.results["pid"] = f"0x{pid:03X}"
        ctx.log(f"Bootloader v{version >> 4}.{version & 0xF}, układ: {describe(pid)}.")
        pids = params.get("pids")
        if isinstance(pids, list) and pids and pid not in pids:
            family = request.family.name if request.family else ""
            ctx.log(f"PID 0x{pid:03X} nie należy do rodziny {family}.", level="warning")
        size = self._flash_size(boot, params)
        if size:
            ctx.log(f"Flash: {size // 1024} KiB od 0x{base:08X}.")
            ctx.results["flash"] = f"{size // 1024} KiB"
        if operation == "identify":
            return
        if operation == "reset":
            boot.go(base)
            ctx.log(f"Start aplikacji poleceniem GO 0x{base:08X}.")
            return
        if operation == "erase":
            ctx.progress(0.1, "Kasowanie")
            boot.mass_erase()
            ctx.log("Flash skasowany (kasowanie całości).")
            return
        if operation == "read":
            if not size:
                raise UniprogError("Nieznany rozmiar flash — wybierz rodzinę układu.")
            phase = _phase(ctx, 0, 1, "Odczyt")
            data = boot.read(base, size, lambda n: self._step(ctx, phase, n / size))
            _save_output(ctx, data, request.file)
            return
        image = ctx.results["image"]
        start = image.base if image.base >= base else (request.address or base) + image.base
        data = image.data
        if size and start + len(data) > base + size:
            raise UniprogError(
                f"Plik ({len(data)} B od 0x{start:08X}) nie mieści się we flash ({size} B)."
            )
        if operation == "program":
            ctx.progress(0.02, "Kasowanie")
            boot.mass_erase()
            ctx.log("Flash skasowany (kasowanie całości).")
            phase = _phase(ctx, 0.05, 0.6 if request.verify else 1, "Zapis")
            boot.write(start, data, lambda n: self._step(ctx, phase, n / len(data)))
            ctx.log(f"Zapisano {len(data)} B od 0x{start:08X}.")
            if request.verify:
                self._verify(ctx, boot, start, data, _phase(ctx, 0.6, 1, "Weryfikacja"))
            if lines:
                link.enter(SEQUENCES["reset"])
                ctx.log("Reset targetu — start aplikacji.")
            return
        self._verify(ctx, boot, start, data, _phase(ctx, 0, 1, "Weryfikacja"))

    def _step(self, ctx: JobContext, phase: Callable[[float], None], fraction: float) -> None:
        phase(fraction)
        self._check_cancel(ctx)

    def _flash_size(self, boot: Stm32Bootloader, params: dict[str, object]) -> int:
        register = params.get("flash_size_reg")
        if not isinstance(register, int):
            return 0
        try:
            raw = boot.read(register, 2)
        except DeviceError:
            return 0
        kib = int.from_bytes(raw, "little")
        return kib * 1024 if 0 < kib < 0xFFFF else 0

    def _verify(
        self,
        ctx: JobContext,
        boot: Stm32Bootloader,
        start: int,
        data: bytes,
        phase: Callable[[float], None],
    ) -> None:
        for offset in range(0, len(data), BLOCK):
            block = data[offset : offset + BLOCK]
            back = boot.read(start + offset, len(block))
            if back != block:
                index = next(i for i, (a, b) in enumerate(zip(block, back, strict=True)) if a != b)
                address = start + offset + index
                raise VerifyError(
                    f"Weryfikacja: różnica pod adresem 0x{address:08X} "
                    f"(plik 0x{block[index]:02X}, flash 0x{back[index]:02X}).",
                    address,
                )
            self._step(ctx, phase, min(offset + BLOCK, len(data)) / len(data))
        ctx.log("Weryfikacja OK.")


def build_uart_job(request: "OperationRequest", resolve: "ToolResolver") -> Job:
    from uniprog.core.operations import OPERATION_TITLES, CheckInputStep

    profile = request.profile
    operation = request.operation
    tool = request.engine == "esptool"
    if operation not in (ESPTOOL_OPERATIONS if tool else STM32_OPERATIONS):
        raise ProfileError(f"Operacja {operation} nie jest dostępna dla silnika UART.")
    if operation in ("program", "verify") and request.file is None:
        raise ProfileError("Wybierz plik.")
    if operation == "read" and tool and request.file is None:
        raise ProfileError("Wybierz plik docelowy odczytu.")
    baudrate = request.baudrate or profile.baud
    refusal = baud_refusal(baudrate, request.uart_software)
    if refusal:
        raise ProfileError(refusal)
    steps: list[Step] = []
    if operation in ("program", "verify"):
        assert request.file is not None
        if tool:
            steps.append(CheckInputStep(request.file, False, request.address))
        else:
            steps.append(LoadImageStep(request.file))
    steps.append(BridgeToolStep(request, resolve) if tool else Stm32UartStep(request))
    if tool:
        baudrate = esptool.ROM_BAUD  # the ROM starts at 115200; esptool switches later
    return Job(
        title=OPERATION_TITLES.get(operation, operation),
        steps=steps,
        requires=interlocks.requirements_for(profile.interface),
        bus="uart",
        bus_hz=float(baudrate),
        uart_line=parse_format(profile.line),
        uart_software=request.uart_software,
        log_record={
            "preset": request.preset,
            "profile": profile.id,
            "family": request.family.id if request.family else "",
            "connector": request.connector,
            "operation": operation,
            "file": request.file.name if request.file else "",
        },
    )
