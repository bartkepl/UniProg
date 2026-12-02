"""OpenOCD/openFPGALoader generators and parsers, process runner on simulated tools."""

import sys
import threading
import time
from pathlib import Path

import pytest

from uniprog.hw import pins
from uniprog.targets.connectors import Interface
from uniprog.tools import fpga, locate, openocd
from uniprog.tools.process import run_process

from docs import REPO

FW = REPO / "fw" / "openocd"


def fake(name: str) -> list[str]:
    return [sys.executable, "-m", f"uniprog.tools.fakes.{name}"]


@pytest.mark.parametrize(("name", "interface"), list(openocd.FW_FILES.items()))
def test_fw_files_match_generator(name: str, interface: Interface) -> None:
    """fw/openocd files are generated from hw/pins.py (narzedzia.md 2.1)."""
    assert (FW / name).read_text(encoding="utf-8") == openocd.adapter_config(interface)


def test_adapter_config_values() -> None:
    swd = openocd.adapter_config(Interface.SWD, serial="UP000001", speed_khz=1000, aux=True)
    assert "ftdi vid_pid 0x1209 0x0001" in swd
    assert "adapter serial UP000001" in swd and "device_desc" not in swd
    assert f"ftdi layout_init 0x{pins.OPENOCD_INIT_SWD:04x} 0xcffb" in swd
    assert "ftdi layout_signal nSRST -oe 0x0060" in swd
    assert "ftdi layout_signal AUX -data 0x0200 -oe 0x0400" in swd
    assert "adapter speed 1000" in swd
    jtag = openocd.adapter_config(Interface.JTAG)
    assert "ftdi layout_init 0x0038 0xcdfb" in jtag
    assert "nSRST -oe 0x0040" in jtag and "SWD_EN" not in jtag
    with pytest.raises(ValueError):
        openocd.adapter_config(Interface.I2C)


def test_openocd_commands(tmp_path: Path) -> None:
    f4 = {"target_cfg": "target/stm32f4x.cfg", "flash_driver": "stm32f2x"}
    image = tmp_path / "fw.bin"
    program = openocd.commands("program", f4, image, 0x08000000)
    assert program.startswith("program {") and program.endswith("} 0x08000000 verify reset exit")
    assert "/" in program and "\\" not in program
    assert "stm32f2x mass_erase 0" in openocd.commands("erase", f4)
    assert "stm32f2x unlock 0" in openocd.commands("rdp-unlock", f4)
    assert "stm32f2x options_read 0" in openocd.commands("option-bytes", f4)
    l4 = {"flash_driver": "stm32l4x"}
    assert "stm32l4x option_read 0 0x20" in openocd.commands("option-bytes", l4)
    h7 = {"flash_driver": "stm32h7x", "option_reg": 0x1C}
    assert "option_read 0 0x1c" in openocd.commands("option-bytes", h7)
    assert "nrf5 mass_erase" in openocd.commands("erase", {"erase_cmd": "nrf5 mass_erase"})
    assert "flash erase_sector 0 0 last" in openocd.commands("erase", {})
    assert not openocd.supports("option-bytes", {"flash_driver": "stm32lx"})
    assert not openocd.supports("rdp-unlock", {})


def test_openocd_parser() -> None:
    parser = openocd.OpenOcdParser()
    for line in (
        "Info : SWD DPIDR 0x2ba01477",
        "** Programming Started **",
        "** Programming Finished **",
        "** Verified OK **",
    ):
        parser.feed(line)
    assert parser.verified and parser.progress == 1.0
    assert parser.info == ["DPIDR 0x2ba01477"]
    failed = openocd.OpenOcdParser()
    failed.feed("Error: checksum mismatch - attempting binary compare")
    assert failed.verify_failed and failed.error.startswith("checksum")


NRF52_LOCKED = (  # OpenOCD 0.12.0-7 (xPack), nRF52 with APPROTECT, board UP000001
    "Info : SWD DPIDR 0x2ba01477",
    "Error: [nrf52.cpu] Could not find MEM-AP to control the core",
    "Error: [nrf52.cpu] Examination failed",
    "nRF52 device has AP lock engaged (see UICR APPROTECT register).",
    "Debug access is denied.",
    "Warn : target nrf52.cpu examination failed",
    "shutdown command invoked",
)


def test_openocd_parser_locked_target() -> None:
    parser = openocd.OpenOcdParser()
    for line in NRF52_LOCKED:
        parser.feed(line)
    assert parser.access_locked and parser.dpidr == "0x2BA01477"
    assert "APPROTECT" in parser.failure() and "0x2BA01477" in parser.failure()
    unreachable = openocd.OpenOcdParser()
    for line in NRF52_LOCKED[:3]:
        unreachable.feed(line)
    assert unreachable.failure().startswith("Rdzeń niedostępny")
    assert openocd.OpenOcdParser().failure() == ""


def test_fpga_arguments_and_parser(tmp_path: Path) -> None:
    args = fpga.arguments("program-flash", "UP000001", tmp_path / "a.fs", 6_000_000)
    assert args[:6] == ["-c", "ft232", "--vid", "0x1209", "--pid", "0x0001"]
    assert "--usb-serial-num" in args and "-f" in args and "--verify" in args
    assert fpga.arguments("identify", "", None)[-1] == "--detect"
    parser = fpga.FpgaParser()
    parser.feed("Erasing: [==========] 100.00%")
    assert parser.progress == pytest.approx(0.3)
    parser.feed("Writing: [=====     ] 50.00%")
    assert parser.progress == pytest.approx(0.5)


def test_version_parsing() -> None:
    assert locate.parse_version(locate.OPENOCD, "Open On-Chip Debugger 0.12.0+dev") == (0, 12, 0)
    assert locate.parse_version(locate.OPENFPGALOADER, "openFPGALoader v1.1.1") == (1, 1, 1)
    assert locate.parse_version(locate.OPENOCD, "garbage") is None


def test_simulated_tools_are_found() -> None:
    for name in locate.TOOLS:
        info = locate.find_tool(name, simulated=True)
        assert info is not None and info.source == "sim" and info.version_ok


def test_user_path_missing_tool(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    assert locate.find_tool("openocd", user_path=str(tmp_path / "none.exe")) is None


def test_run_process_collects_lines() -> None:
    seen: list[str] = []
    result = run_process([*fake("openocd"), "-c", "init; shutdown"], seen.append)
    assert result.returncode == 0
    assert any("DPIDR" in line for line in seen)
    assert seen == result.lines


def test_run_process_cancel(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNIPROG_FAKE_SCENARIO", "slow")
    stop = threading.Event()
    threading.Timer(0.3, stop.set).start()
    start = time.monotonic()
    result = run_process([*fake("openfpgaloader"), "-f", "x.fs"], lambda _: None, stop.is_set)
    assert result.cancelled
    assert time.monotonic() - start < 5


def test_run_process_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNIPROG_FAKE_SCENARIO", "slow")
    result = run_process([*fake("openfpgaloader"), "-f", "x.fs"], lambda _: None, timeout_s=0.3)
    assert result.timed_out
