"""Simulated esptool v5: talks to the RFC 2217 bridge of the program (reset sequence over
RTS / DTR, one SLIP sync frame) and prints a recorded transcript."""

import time

from uniprog.tools.fakes import argument_after, emit, run, scenario, write_file

SIZE = 4 << 20
SYNC_REPLY = bytes((0xC0, 0x01, 0x08))
SYNC = b"\xc0\x00\x08\x24\x00\x00\x00\x00\x00\x07\x07\x12\x20" + b"\x55" * 32 + b"\xc0"


def _open(url: str):  # type: ignore[no-untyped-def]
    import serial

    return serial.serial_for_url(url, baudrate=115_200, timeout=0.5)


def _connect(port, reset: bool) -> bool:  # type: ignore[no-untyped-def]
    if reset:  # esptool ClassicReset
        port.dtr = False
        port.rts = True
        time.sleep(0.1)
        port.dtr = True
        port.rts = False
        time.sleep(0.05)
        port.dtr = False
    for _ in range(5):
        port.reset_input_buffer()
        port.write(SYNC)
        answer = port.read(14)
        if answer.startswith(SYNC_REPLY):
            return True
    return False


def _hard_reset(port) -> None:  # type: ignore[no-untyped-def]
    port.rts = True
    time.sleep(0.1)
    port.rts = False


def main(args: list[str]) -> int:
    if args[:1] == ["version"]:
        emit(["esptool v5.7.0", "5.7.0"])
        return 0
    port = _open(argument_after(args, "--port"))
    try:
        return _session(args, port)
    finally:
        port.close()


def _session(args: list[str], port) -> int:  # type: ignore[no-untyped-def]
    emit(["esptool v5.7.0", "Connecting..."])
    if scenario() == "error" or not _connect(port, argument_after(args, "--before") != "no-reset"):
        emit(
            [
                "",
                "A fatal error occurred: Failed to connect to ESP32-C3: No serial data received.",
            ]
        )
        return 2
    emit(
        [
            "Chip type:          ESP32-C3 (QFN32) (revision v0.4)",
            "Features:           Wi-Fi, BT 5 (LE), Single Core, 160MHz",
            "Crystal frequency:  40MHz",
            "MAC:                84:f7:03:00:00:01",
            "Uploading stub flasher...",
            "Running stub flasher...",
        ]
    )
    if "flash-id" in args:
        emit(["Flash manufacturer: c8", "Flash device: 4016", "Detected flash size: 4MB"])
    elif "erase-flash" in args:
        emit(
            [
                "Erasing flash memory (this may take a while)...",
                "Flash memory erased successfully.",
            ],
            0.05,
        )
    elif "read-flash" in args:
        path = args[-1]
        emit(
            ["Reading 4194304 bytes from 0x0...", "Reading [=====>        ] 50.0% 2097152/4194304"],
            0.05,
        )
        write_file(path, SIZE)
        emit(["Read 4194304 bytes from 0x00000000 in 4.0 seconds."])
    elif "write-flash" in args:
        emit(["Writing at 0x00000000 [==========>   ] 66.7% 2048/3072 bytes..."], 0.05)
        emit(["Wrote 3072 bytes at 0x00000000 in 0.1 seconds.", "Hash of data verified."])
    elif "verify-flash" in args:
        if scenario() == "verify-fail":
            emit(
                [
                    "Verifying 0xc00 (3072) bytes at 0x00000000 in flash against file...",
                    "A fatal error occurred: Verification failed.",
                ]
            )
            return 2
        emit(["Verification successful (digest matched)."])
    if argument_after(args, "--after") == "hard-reset":
        emit(["Hard resetting via RTS pin..."])
        _hard_reset(port)
    return 0


if __name__ == "__main__":
    run(main)
