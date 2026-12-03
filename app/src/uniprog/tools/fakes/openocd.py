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
        emit(option_session(commands))
    emit(["shutdown command invoked"])
    return 0


def option_session(commands: str) -> list[str]:
    """Option bytes of the four STM32 flash drivers (OpenOCD 0.12.0 output formats).

    A write in the same command string changes the value printed by the read after it;
    the ``verify-fail`` scenario ignores the write.
    """
    f1 = {"wdg": "soft", "stop": "no ", "stdby": "no ", "data": 0x00FF}
    f2 = 0x0EC
    reg = 0xFFEFF8AA
    lines: list[str] = []
    for command in (c.strip() for c in commands.split(";")):
        words = command.split()
        keep = scenario() == "verify-fail"
        if command.startswith("stm32f1x options_write") and not keep:
            f1["wdg"] = "soft" if "SWWDG" in words else "hard"
            f1["stop"] = "no " if "NORSTSTOP" in words else ""
            f1["stdby"] = "no " if "NORSTSTNDBY" in words else ""
            f1["data"] = int(words[words.index("USEROPT") + 1], 0)
            lines += ["stm32x write options complete.", "INFO: power cycle is required"]
        elif command.startswith("stm32f1x options_read"):
            lines += [
                "option byte register = 0x3fffffc",
                "write protection register = 0xffffffff",
                "read protection: off",
                f"watchdog: {f1['wdg']}ware",
                f"stop mode: {f1['stop']}reset generated upon entry",
                f"standby mode: {f1['stdby']}reset generated upon entry",
                f"user data = 0x{f1['data']:02x}",
            ]
        elif command.startswith("stm32f2x options_write") and not keep:
            f2 = int(words[3], 0)
            lines += ["stm32f2x write options complete."]
        elif command.startswith("stm32f2x options_read"):
            lines += [f"stm32f2x user_options 0x{f2:03X}"]
        elif " option_write " in command and not keep:
            value, mask = int(words[4], 0), int(words[5], 0)
            reg = (reg & ~mask) | (value & mask)
            lines += [f"{words[0]} Option written."]
        elif " option_read " in command:
            lines += [f"Option Register: <0x400220{int(words[3], 0):02x}> = 0x{reg:08x}"]
    return lines


if __name__ == "__main__":
    run(main)
