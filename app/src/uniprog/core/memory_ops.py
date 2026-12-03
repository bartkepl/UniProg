"""Jobs of the built-in memory engines: I2C EEPROM and SPI NOR (doc/app/pamieci.md).

Each step switches the control lines into the bus mode, does the work and always
returns to the default state, also after an error (WN-04).
"""

import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from uniprog.core import interlocks, modes
from uniprog.core.jobs import Job, JobContext, Step
from uniprog.errors import CancelledError, ProfileError, UniprogError
from uniprog.hw import pins
from uniprog.memories import hexfile
from uniprog.memories.i2c_eeprom import EepromType, I2cEeprom, scan
from uniprog.memories.spi_nor import BP_MASK, SpiNor

if TYPE_CHECKING:
    from uniprog.core.operations import OperationRequest

I2C_OPERATIONS = {"scan", "read", "program", "verify", "erase"}
SPI_OPERATIONS = {"identify", "read", "erase", "program", "verify", "unprotect", "load-sram"}
ICE40_RESET_S = 0.001
ICE40_CLEAR_S = 0.002
"""Wait after the CRESET_B release (>= 1200 us, configuration memory clearing)."""
ICE40_CHUNK = 4096
ICE40_DUMMY = bytes(13)
"""104 clocks after the bitstream (>= 49 required to start the user design)."""
ICE40_CDONE_TIMEOUT_S = 0.05
DEFAULT_I2C_KHZ = 100
DEFAULT_SPI_KHZ = 6000


def _phase(ctx: JobContext, start: float, end: float, text: str) -> Callable[[float], None]:
    return lambda f: ctx.progress(start + (end - start) * f, text)


class LoadImageStep:
    title = "Wczytanie pliku"
    weight = 0.05

    def __init__(self, path: Path) -> None:
        self.path = path

    def run(self, ctx: JobContext) -> None:
        from uniprog.core.operations import sha256

        if not self.path.is_file():
            raise ProfileError(f"Nie znaleziono pliku: {self.path}")
        image = hexfile.load(self.path)
        if not image.data:
            raise ProfileError("Plik nie zawiera danych.", str(self.path))
        ctx.results["image"] = image
        ctx.results["sha256"] = sha256(self.path)
        ctx.log(
            f"Plik {self.path.name}: {len(image.data)} B od adresu 0x{image.base:X}, "
            f"SHA-256 {ctx.results['sha256']}"
        )


def _save_output(ctx: JobContext, data: bytes, output: Path | None) -> None:
    ctx.results["data"] = data
    if output is not None:
        hexfile.save(output, data)
        ctx.log(f"Zapisano odczyt do pliku {output} ({len(data)} B).")


class I2cStep:
    weight = 1.0

    def __init__(self, request: "OperationRequest") -> None:
        self.request = request
        self.title = request.operation

    def run(self, ctx: JobContext) -> None:
        assert ctx.control is not None and ctx.i2c is not None
        request = self.request
        params = request.family.params if request.family else {}
        try:
            modes.enter_i2c(ctx.control, request.allow_power, ctx.log)
            if request.operation == "scan":
                found = scan(ctx.i2c)
                ctx.results["scan"] = found
                text = ", ".join(f"0x{a:02X}" for a in found) or "brak"
                ctx.log(f"Urządzenia na magistrali I2C: {text}")
                return
            eeprom = I2cEeprom(ctx.i2c, EepromType.from_params(params), request.i2c_address)
            if request.operation == "read":
                data = eeprom.read(0, None, _phase(ctx, 0, 1, "Odczyt"), ctx.cancelled)
                _save_output(ctx, data, request.file)
            elif request.operation == "erase":
                with modes.write_protect_forced_low(ctx.control):
                    eeprom.erase(_phase(ctx, 0, 1, "Kasowanie"), ctx.cancelled)
            else:
                image = ctx.results["image"]
                start, data = image.base, image.data
                if start + len(data) > eeprom.kind.size:
                    raise UniprogError(
                        f"Plik ({len(data)} B od 0x{start:X}) nie mieści się w pamięci "
                        f"({eeprom.kind.size} B)."
                    )
                if request.operation == "program":
                    with modes.write_protect_forced_low(ctx.control):
                        eeprom.write(start, data, _phase(ctx, 0, 0.6, "Zapis"), ctx.cancelled)
                    if request.verify:
                        eeprom.verify(
                            start, data, _phase(ctx, 0.6, 1, "Weryfikacja"), ctx.cancelled
                        )
                else:
                    eeprom.verify(start, data, _phase(ctx, 0, 1, "Weryfikacja"), ctx.cancelled)
                    ctx.log("Weryfikacja OK.")
        finally:
            modes.exit_i2c(ctx.control)


class SpiStep:
    weight = 1.0

    def __init__(self, request: "OperationRequest") -> None:
        self.request = request
        self.title = request.operation

    def run(self, ctx: JobContext) -> None:
        assert ctx.control is not None and ctx.spi is not None
        request = self.request
        try:
            modes.enter_spi(ctx.control, request.host_reset)
            if request.host_reset:
                ctx.log("Host na złączu 10-pin trzymany w resecie (pin 10).")
            flash = SpiNor(ctx.spi)
            info = flash.identify()
            ctx.results["flash"] = info.describe()
            ctx.log(f"Pamięć: {info.describe()}")
            operation = request.operation
            if operation == "identify":
                return
            if operation == "unprotect":
                changed = flash.unprotect()
                ctx.log("Ochrona bloków zdjęta." if changed else "Pamięć nie była chroniona.")
                return
            if operation == "read":
                data = flash.read(0, None, _phase(ctx, 0, 1, "Odczyt"), ctx.cancelled)
                _save_output(ctx, data, request.file)
                return
            if ctx.spi.exchange(b"\x05", 1)[0] & BP_MASK and operation in ("erase", "program"):
                raise UniprogError(
                    "Pamięć ma włączoną ochronę bloków (bity BP). Użyj „Zdejmij ochronę”."
                )
            if operation == "erase":
                flash.erase_chip(_phase(ctx, 0, 1, "Kasowanie"), ctx.cancelled)
                return
            image = ctx.results["image"]
            start, data = image.base, image.data
            if start + len(data) > info.size:
                raise UniprogError(
                    f"Plik ({len(data)} B od 0x{start:X}) nie mieści się w pamięci ({info.size} B)."
                )
            if operation == "program":
                flash.erase_range(start, len(data), _phase(ctx, 0, 0.3, "Kasowanie"), ctx.cancelled)
                flash.program(start, data, _phase(ctx, 0.3, 0.75, "Zapis"), ctx.cancelled)
                if request.verify:
                    flash.verify(start, data, _phase(ctx, 0.75, 1, "Weryfikacja"), ctx.cancelled)
            else:
                flash.verify(start, data, _phase(ctx, 0, 1, "Weryfikacja"), ctx.cancelled)
                ctx.log("Weryfikacja OK.")
        finally:
            modes.exit_spi(ctx.control)


class Ice40SramStep:
    """iCE40 SRAM load in SPI slave mode (WF-43; sequence as iceprog -S, Lattice
    FPGA-TN-02001): CRESET_B low (pin 10, ``RST10_DIR``) with SS_B low, CRESET_B release
    selects slave mode, wait for the configuration memory to clear, bitstream in one CS#
    frame, dummy clocks, CDONE read on AUX (pin 7, U11 towards the programmer)."""

    title = "Ładowanie SRAM"
    weight = 1.0

    def run(self, ctx: JobContext) -> None:
        assert ctx.control is not None and ctx.spi is not None
        image = ctx.results["image"]
        data = bytes(image.data)
        control, spi = ctx.control, ctx.spi
        try:
            modes.enter_spi(control, host_reset=True)
            spi.exchange(b"\x00", start=True, stop=False)
            time.sleep(ICE40_RESET_S)
            control.write(0, pins.RST10_DIR)
            time.sleep(ICE40_CLEAR_S)
            for offset in range(0, len(data), ICE40_CHUNK):
                if ctx.cancelled():
                    raise CancelledError()
                spi.exchange(data[offset : offset + ICE40_CHUNK], start=False, stop=False)
                ctx.progress(offset / len(data), "Ładowanie SRAM")
            spi.exchange(ICE40_DUMMY, start=False, stop=True)
            deadline = time.monotonic() + ICE40_CDONE_TIMEOUT_S
            while not control.read() & pins.AUX_DATA:
                if time.monotonic() > deadline:
                    raise UniprogError(
                        "CDONE nie przeszedł w stan wysoki — układ nie przyjął konfiguracji "
                        "(plik, połączenie SPI_SI/SPI_SO, zasilanie).",
                        f"{len(data)} B",
                    )
                time.sleep(0.002)
            ctx.log(f"SRAM iCE40 załadowany ({len(data)} B), CDONE = 1.")
        finally:
            # DEFAULT keeps CRESET_B released: a loaded design keeps running.
            modes.exit_spi(control)


def build_memory_job(request: "OperationRequest") -> Job:
    from uniprog.core.operations import OPERATION_TITLES

    profile = request.profile
    operation = request.operation
    i2c = request.engine == "i2c-builtin"
    allowed = I2C_OPERATIONS if i2c else SPI_OPERATIONS
    if operation not in allowed:
        raise ProfileError(f"Operacja {operation} nie jest dostępna dla tej pamięci.")
    if i2c and request.family is None:
        raise ProfileError("Wybierz typ pamięci.")
    if operation in ("program", "verify", "load-sram") and request.file is None:
        raise ProfileError("Wybierz plik.")
    if operation == "load-sram" and (request.connector != "tc2050" or not profile.host_reset):
        raise ProfileError("Ładowanie SRAM wymaga złącza TC2050 (CRESET_B na pinie 10).")
    if request.host_reset and (i2c or request.connector != "tc2050" or not profile.host_reset):
        raise ProfileError("Reset hosta jest dostępny tylko dla SPI na złączu TC2050.")
    steps: list[Step] = []
    if operation in ("program", "verify", "load-sram"):
        assert request.file is not None
        steps.append(LoadImageStep(request.file))
    if operation == "load-sram":
        steps.append(Ice40SramStep())
    else:
        steps.append(I2cStep(request) if i2c else SpiStep(request))
    speed = request.speed_khz or (DEFAULT_I2C_KHZ if i2c else DEFAULT_SPI_KHZ)
    title = OPERATION_TITLES.get(operation, operation)
    return Job(
        title=title,
        steps=steps,
        requires=interlocks.requirements_for(profile.interface),
        bus="i2c" if i2c else "spi",
        bus_hz=speed * 1000.0,
        log_record={
            "preset": request.preset,
            "profile": profile.id,
            "family": request.family.id if request.family else "",
            "connector": request.connector,
            "operation": operation,
            "file": request.file.name if request.file else "",
        },
    )
