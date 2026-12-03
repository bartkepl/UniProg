"""Simulated flashrom 1.8.0 with ft2232_spi type=uniprog (W25Q80 on the probe)."""

from pathlib import Path

from uniprog.tools.fakes import emit, run, scenario

SIZE = 1 << 20
HEADER = [
    "flashrom 1.8.0 on Windows 10.0 (x86_64)",
    "flashrom is free software, get the source code at https://flashrom.org",
    "",
    "Using clock_gettime for delay loops (clk_id: 1, resolution: 100ns).",
    'Found Winbond flash chip "W25Q80.V" (1024 kB, SPI) on ft2232_spi.',
]


def _value(args: list[str], option: str) -> str:
    return args[args.index(option) + 1] if option in args else ""


def main(args: list[str]) -> int:
    if "--version" in args:
        emit(["flashrom 1.8.0 on Windows 10.0 (x86_64)"])
        return 0
    if scenario() == "error":
        emit([*HEADER[:4], "No EEPROM/flash device found."])
        return 1
    emit(HEADER)
    if "--flash-name" in args:
        emit(['vendor="Winbond" name="W25Q80.V"'])
        return 0
    if "--wp-disable" in args:
        emit(
            [
                "Disabled hardware protection",
                "Configured protection range: start=0x000000 length=0x000000 (none)",
            ]
        )
        return 0
    if "-E" in args:
        emit(["Erasing and writing flash chip... Erase/write done."], 0.05)
        return 0
    if "-r" in args:
        emit(["Reading flash..."], 0.05)
        Path(_value(args, "-r")).write_bytes(b"\xff" * SIZE)
        emit(["done."])
        return 0
    if "-w" in args:
        emit(
            ["Reading old flash chip contents... done.", "Erasing and writing flash chip..."], 0.05
        )
        emit(["Erase/write done."])
        if "-n" not in args:
            emit(["Verifying flash..."], 0.05)
            if scenario() == "verify-fail":
                emit(["VERIFY FAILED at 0x00000123! Expected=0x12, Found=0xff"])
                return 3
            emit(["VERIFIED."])
        return 0
    if "-v" in args:
        emit(["Verifying flash..."], 0.05)
        if scenario() == "verify-fail":
            emit(["VERIFY FAILED at 0x00000123! Expected=0x12, Found=0xff"])
            return 3
        emit(["VERIFIED."])
        return 0
    emit(["No operations were specified."])
    return 1


if __name__ == "__main__":
    run(main)
