"""Simulated openFPGALoader 1.1.1 (output recorded from Gowin GW1N-9 sessions)."""

from uniprog.tools.fakes import emit, run, scenario

DETECT = [
    "empty",
    "Jtag frequency : requested 6.00MHz   -> real 6.00MHz  ",
    "index 0:",
    "\tidcode 0x100481b",
    "\tmanufacturer Gowin",
    "\tfamily GW1N",
    "\tmodel  GW1N(R)-9C",
    "\tirlength 8",
]


def bar(stage: str) -> list[str]:
    return [f"{stage}: [{'=' * (p // 10):<10}] {p:.2f}%" for p in range(0, 101, 20)]


def main(args: list[str]) -> int:
    if "--Version" in args:
        emit(["openFPGALoader v1.1.1"])
        return 0
    if scenario() == "error":
        emit(
            [
                "unable to open ftdi device: -3 (device not found)",
                "JTAG init failed with: unable to open ftdi device",
            ]
        )
        return 1
    if "--detect" in args:
        emit(DETECT)
        return 0
    emit([*DETECT[1:2], "Parse file Parse file DONE", "Programming: "])
    if "-f" in args:
        emit(bar("Erasing"), 0.02)
        emit(bar("Writing"), 0.02)
        if "--verify" in args:
            if scenario() == "verify-fail":
                emit(["Verifying: [==        ] 20.00%", "Error: verify failed at 0x000123"])
                return 1
            emit(bar("Verifying"), 0.02)
        emit(["Done"])
        return 0
    emit(bar("Load SRAM"), 0.02)
    emit(["Done", "SRAM Flash: Success"])
    return 0


if __name__ == "__main__":
    run(main)
