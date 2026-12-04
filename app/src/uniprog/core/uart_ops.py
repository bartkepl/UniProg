"""Jobs of the UART engines (ADR 0016, steps U-3 to U-5): STM32 bootloader (AN3155),
esptool over the RFC 2217 bridge, AVR UPDI and the MSP430 FRAM bootloader (SLAU550).

The job runs in a UART session (``Job.bus = "uart"``); reset and AUX for the entry
sequence come from the UART link (``core/uart_entry.py``), available on the 10-pin
connector only. On the 6-pin connector the user starts the bootloader by hand.
"""

import contextlib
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
from uniprog.memories import msp430_bsl, updi
from uniprog.memories.stm32_boot import BLOCK, Stm32Bootloader, describe
from uniprog.tools import esptool

if TYPE_CHECKING:
    from uniprog.core.operations import OperationRequest, ToolResolver

STM32_OPERATIONS = {"identify", "program", "verify", "erase", "read", "reset"}
ESPTOOL_OPERATIONS = STM32_OPERATIONS
UPDI_OPERATIONS = STM32_OPERATIONS
MSP430_OPERATIONS = {"identify", "program", "verify", "erase", "reset"}
"""No read: the BSL password (vector table) of a programmed device is not known."""
ENGINE_OPERATIONS = {
    "stm32-uart": STM32_OPERATIONS,
    "esptool": ESPTOOL_OPERATIONS,
    "updi": UPDI_OPERATIONS,
    "msp430-bsl": MSP430_OPERATIONS,
}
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


def _first_difference(
    expected: bytes, actual: bytes, start: int, what: str, width: int = 8
) -> VerifyError:
    index = next(i for i, (a, b) in enumerate(zip(expected, actual, strict=True)) if a != b)
    address = start + index
    return VerifyError(
        f"Weryfikacja: różnica pod adresem 0x{address:0{width}X} "
        f"(plik 0x{expected[index]:02X}, {what} 0x{actual[index]:02X}).",
        address,
    )


def _image_start(image_base: int, memory_base: int, address: int | None) -> int:
    """Absolute addresses stay; offsets (BIN, AVR HEX from 0) start at the memory base."""
    if image_base >= memory_base:
        return image_base
    return (address if address is not None else memory_base) + image_base


class UpdiStep:
    """AVR UPDI (tinyAVR 0/1/2, megaAVR 0): one-wire link TXD through 1 kOhm + RXD."""

    weight = 1.0

    def __init__(self, request: "OperationRequest") -> None:
        self.request = request
        self.title = request.operation

    def _step(self, ctx: JobContext, phase: Callable[[float], None], fraction: float) -> None:
        phase(fraction)
        if ctx.cancelled():
            raise CancelledError()

    def run(self, ctx: JobContext) -> None:
        link = ctx.uart
        assert link is not None
        request = self.request
        params = request.family.params if request.family else {}
        base = int(params.get("flash_base", 0x8000))
        size = int(params.get("flash_size", 0))
        page = int(params.get("page_size", 64))
        transport = "programowy" if link.software else "sprzętowy"
        ctx.log(f"UPDI {link.baudrate} bit/s, {link.line}, transport {transport}.")
        dev = updi.Updi(link, link.baudrate)
        sib = dev.connect()
        ctx.log(f"Interfejs UPDI: {sib}.")
        try:
            self._operation(ctx, dev, base, size, page)
        finally:
            with contextlib.suppress(DeviceError):
                dev.leave()

    def _enter(self, ctx: JobContext, dev: updi.Updi) -> None:
        dev.enter_programming()
        signature = dev.signature()
        ctx.results["signature"] = f"0x{signature:06X}"
        ctx.log(f"Układ: {updi.describe(signature)}.")
        expected = self.request.family.params.get("signature") if self.request.family else None
        if isinstance(expected, int) and expected != signature:
            ctx.log(
                f"Sygnatura 0x{signature:06X} różni się od wybranej rodziny (0x{expected:06X}).",
                level="warning",
            )

    def _operation(self, ctx: JobContext, dev: updi.Updi, base: int, size: int, page: int) -> None:
        request = self.request
        operation = request.operation
        if operation == "reset":
            ctx.log("Reset targetu przez UPDI (ASI_RESET_REQ).")
            return
        if operation in ("erase", "program"):
            ctx.progress(0.02, "Kasowanie")
            dev.chip_erase()
            ctx.log("Układ skasowany (CHIPERASE: flash, EEPROM bez EESAVE, bity blokady).")
            if operation == "erase":
                return
        self._enter(ctx, dev)
        if operation == "identify":
            return
        if operation == "read":
            if not size:
                raise UniprogError("Nieznany rozmiar flash — wybierz rodzinę układu.")
            phase = _phase(ctx, 0, 1, "Odczyt")
            data = dev.read(base, size, lambda n: self._step(ctx, phase, n / size))
            _save_output(ctx, data, request.file)
            return
        image = ctx.results["image"]
        start = _image_start(image.base, base, request.address)
        data = image.data
        if size and (start < base or start + len(data) > base + size):
            raise UniprogError(
                f"Plik ({len(data)} B od 0x{start:04X}) nie mieści się we flash "
                f"(0x{base:04X}, {size} B)."
            )
        if operation == "program":
            phase = _phase(ctx, 0.05, 0.6 if request.verify else 1, "Zapis")
            first = start - (start - base) % page
            padded = bytes([0xFF]) * (start - first) + data
            padded += bytes([0xFF]) * (-len(padded) % page)
            for offset in range(0, len(padded), page):
                chunk = padded[offset : offset + page]
                if chunk.count(0xFF) != len(chunk):
                    dev.write_page(first + offset, chunk)
                self._step(ctx, phase, (offset + page) / len(padded))
            ctx.log(f"Zapisano {len(data)} B od 0x{start:04X} (strony {page} B).")
            if not request.verify:
                return
            phase = _phase(ctx, 0.6, 1, "Weryfikacja")
        else:
            phase = _phase(ctx, 0, 1, "Weryfikacja")
        back = dev.read(start, len(data), lambda n: self._step(ctx, phase, n / len(data)))
        if back != data:
            raise _first_difference(data, back, start, "flash", 4)
        ctx.log("Weryfikacja OK.")


class Msp430BslStep:
    """MSP430 FRAM bootloader: entry by TEST (AUX, pin 7) and RST (pin 10)."""

    weight = 1.0

    def __init__(self, request: "OperationRequest") -> None:
        self.request = request
        self.title = request.operation

    def _step(self, ctx: JobContext, phase: Callable[[float], None], fraction: float) -> None:
        phase(fraction)
        if ctx.cancelled():
            raise CancelledError()

    def run(self, ctx: JobContext) -> None:
        link = ctx.uart
        assert link is not None
        request = self.request
        params = request.family.params if request.family else {}
        base = int(params.get("fram_base", 0x4400))
        lines = lines_available(request) and request.entry
        operation = request.operation
        if operation == "reset":
            if not lines:
                raise UniprogError(
                    "Reset bez linii sterujących wymaga hasła BSL — użyj złącza 10-pin "
                    "albo przycisku reset targetu."
                )
            link.enter(SEQUENCES["reset"])
            ctx.log("Reset targetu (pin 10), TEST niesterowany — start aplikacji.")
            return
        if lines:
            link.enter(SEQUENCES[request.profile.entry])
            ctx.log("Wejście do BSL: dwa impulsy TEST (AUX, pin 7) przy RST = 0 (pin 10).")
        transport = "programowy" if link.software else "sprzętowy"
        ctx.log(f"UART {link.baudrate} bit/s, {link.line}, transport {transport}.")
        bsl = msp430_bsl.Msp430Bsl(link.port)
        version = bsl.probe()
        if version is None:
            ctx.log("BSL odpowiada, polecenia chronione hasłem (wektory 0xFFE0-0xFFFF).")
        else:
            ctx.log(f"BSL {msp430_bsl.describe_version(version)}.")
        if operation == "identify":
            return
        if operation in ("erase", "program"):
            self._erase(ctx, bsl, lines)
            if operation == "erase":
                return
            bsl.password(msp430_bsl.BLANK_PASSWORD)
        image = ctx.results["image"]
        absolute = request.file is not None and request.file.suffix.lower() != ".bin"
        start = image.base if absolute else _image_start(image.base, base, request.address)
        data = image.data
        if start < base or start + len(data) > 0x10000:
            raise UniprogError(
                f"Plik ({len(data)} B od 0x{start:04X}) wykracza poza FRAM (0x{base:04X}-0xFFFF)."
            )
        if operation == "verify":
            password = msp430_bsl.password_from(data, start)
            if password is None:
                raise UniprogError(
                    "Plik nie obejmuje tablicy wektorów 0xFFE0-0xFFFF — brak hasła BSL."
                )
            ctx.log(
                "Hasło BSL z wektorów pliku (inny plik niż zawartość układu skasuje FRAM).",
                level="warning",
            )
            self._unlock(bsl, password)
            self._verify(ctx, bsl, start, data, _phase(ctx, 0, 1, "Weryfikacja"))
            return
        phase = _phase(ctx, 0.05, 0.6 if request.verify else 0.95, "Zapis")
        bsl.write(start, data, lambda n: self._step(ctx, phase, n / len(data)))
        ctx.log(f"Zapisano {len(data)} B od 0x{start:04X} (bloki 0xFF pominięte).")
        if request.verify:
            self._verify(ctx, bsl, start, data, _phase(ctx, 0.6, 0.95, "Weryfikacja"))
        if lines:
            link.enter(SEQUENCES["reset"])
            ctx.log("Reset targetu — start aplikacji.")
        else:
            vector = msp430_bsl.password_from(data, start)
            if vector is not None:
                entry = int.from_bytes(vector[-2:], "little")
                bsl.load_pc(entry)
                ctx.log(f"Start aplikacji poleceniem Load PC 0x{entry:04X}.")

    def _unlock(self, bsl: msp430_bsl.Msp430Bsl, password: bytes) -> None:
        try:
            bsl.password(password)
        except DeviceError as error:
            raise DeviceError(
                "BSL MSP430 odrzucił hasło — układ wykonał kasowanie FRAM (SLAU550 4.1.5.2).",
                error.details,
            ) from error

    def _erase(self, ctx: JobContext, bsl: msp430_bsl.Msp430Bsl, lines: bool) -> None:
        ctx.progress(0.02, "Kasowanie")
        try:
            bsl.mass_erase()
            ctx.log("FRAM skasowana (Mass Erase).")
        except msp430_bsl.BslMessageError as error:
            if error.code != msp430_bsl.UNKNOWN_COMMAND:
                raise
            # FR4xx/FR2xx without Mass Erase: a wrong password erases (SLAU550 4.1.5.3).
            with contextlib.suppress(DeviceError):
                bsl.password(bytes(msp430_bsl.PASSWORD_SIZE))
            ctx.log("FRAM skasowana (hasło spoza układu, SLAU550 4.1.5.3).")
        if lines:  # FR5xx/FR6xx restart without a response: enter the BSL again
            link = ctx.uart
            assert link is not None
            link.enter(SEQUENCES[self.request.profile.entry])

    def _verify(
        self,
        ctx: JobContext,
        bsl: msp430_bsl.Msp430Bsl,
        start: int,
        data: bytes,
        phase: Callable[[float], None],
    ) -> None:
        """Blocks other than 0xFF only: the gaps of the file are not part of the image."""
        size = msp430_bsl.BLOCK
        for offset in range(0, len(data), size):
            block = data[offset : offset + size]
            if block.count(0xFF) != len(block):
                back = bsl.read(start + offset, len(block))
                if back != block:
                    raise _first_difference(block, back, start + offset, "FRAM", 4)
            self._step(ctx, phase, min(offset + size, len(data)) / len(data))
        ctx.log("Weryfikacja OK.")


def build_uart_job(request: "OperationRequest", resolve: "ToolResolver") -> Job:
    from uniprog.core.operations import OPERATION_TITLES, CheckInputStep

    profile = request.profile
    operation = request.operation
    tool = request.engine == "esptool"
    if operation not in ENGINE_OPERATIONS.get(request.engine, set()):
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
    step: Step
    if tool:
        step = BridgeToolStep(request, resolve)
    elif request.engine == "updi":
        step = UpdiStep(request)
    elif request.engine == "msp430-bsl":
        step = Msp430BslStep(request)
    else:
        step = Stm32UartStep(request)
    steps.append(step)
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
