"""Simulated OpenOCD 0.12.0 (output recorded from STM32 sessions; ``locked``: nRF52 with
APPROTECT, recorded on board UP000001)."""

import re

from uniprog.tools.fakes import argument_after, emit, run, scenario, write_file

BANNER = [
    "Open On-Chip Debugger 0.12.0 (2023-01-14-23:37)",
    "Licensed under GNU GPL v2",
    "For bug reports, read",
    "\thttp://openocd.org/doc/doxygen/bugs.html",
]
CONNECT = [
    "Info : clock speed 4000 kHz",
    "Info : SWD DPIDR 0x2ba01477",
    "Info : [stm32f4x.cpu] Cortex-M4 r0p1 processor detected",
    "Info : [stm32f4x.cpu] target has 6 breakpoints, 4 watchpoints",
    "Info : device id = 0x10076413",
    "Info : flash size = 512 KiB",
]

LOCKED = [
    "Info : clock speed 1000 kHz",
    "Info : SWD DPIDR 0x2ba01477",
    "Error: [nrf52.cpu] Could not find MEM-AP to control the core",
    "Error: [nrf52.cpu] Examination failed",
    "****** WARNING ******",
    "nRF52 device has AP lock engaged (see UICR APPROTECT register).",
    "Debug access is denied.",
    "Use 'nrf52_recover' to erase and unlock the device.",
    "Warn : target nrf52.cpu examination failed",
    "shutdown command invoked",
]


def main(args: list[str]) -> int:
    if "--version" in args:
        emit(BANNER[:1])
        return 0
    commands = argument_after(args, "-c")
    emit(BANNER)
    if scenario() == "error":
        emit(["Error: libusb_open() failed with LIBUSB_ERROR_NOT_FOUND", "Error: open failed"])
        return 1
    if scenario() == "locked":
        emit(LOCKED, 0.02)
        return 0  # OpenOCD exits with 0 after init although the core is not examined
    emit(CONNECT, 0.02)
    if commands.startswith("program "):
        emit(["** Programming Started **", "Info : erasing sector 0", "Info : erasing sector 1"])
        emit(["** Programming Finished **", "** Verify Started **"], 0.05)
        if scenario() == "verify-fail":
            emit(["Error: checksum mismatch - attempting binary compare", "** Verify Failed **"])
            return 1
        emit(["** Verified OK **", "** Resetting Target **", "shutdown command invoked"])
        return 0
    if "verify_image" in commands:
        if scenario() == "verify-fail":
            emit(
                [
                    "Error: checksum mismatch - attempting binary compare",
                    "diff 0 address 0x08000004",
                ]
            )
            return 1
        emit(["verified 1024 bytes in 0.050000s (20.000 KiB/s)", "shutdown command invoked"])
        return 0
    match = re.search(r"read_bank 0 \{([^}]*)\}", commands)
    if match:
        write_file(match.group(1), 4096)
        emit(["wrote 4096 bytes to file in 0.200000s (20.000 KiB/s)"], 0.05)
    if "mass_erase" in commands:
        emit(["Info : device id = 0x10076413", "stm32x mass erase complete"], 0.05)
    if "unlock" in commands:
        emit(
            [
                "stm32x unlocked.",
                "INFO: a reset or power cycle is required for the new settings to take effect.",
            ]
        )
    if "option" in commands:
        emit(["Option Register: <0x1fffc000> = 0x0fffaaed", "read protection: 0xaa (level 0)"])
    emit(["shutdown command invoked"])
    return 0


if __name__ == "__main__":
    run(main)
