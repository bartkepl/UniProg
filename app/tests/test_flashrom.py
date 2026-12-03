"""flashrom engine with the own build (ADR 0014, WF-41)."""

import re
from pathlib import Path

import pytest

from test_gui_operations import run, set_vref
from uniprog.core.events import DeviceState
from uniprog.gui.main_window import MainWindow
from uniprog.hw import pins
from uniprog.hw.sim import SimProvider
from uniprog.storage.settings import Settings
from uniprog.targets import loader
from uniprog.tools import flashrom, locate

PROFILES, _ = loader.load_builtin()
PATCH = (
    Path(__file__).resolve().parents[2]
    / "tools"
    / "flashrom"
    / "patches"
    / "0001-ft2232-spi-type-uniprog.patch"
)


def test_divisor_and_programmer() -> None:
    assert flashrom.divisor(30_000) == 2
    assert flashrom.divisor(6000) == 10
    assert flashrom.divisor(7000) == 10  # 60/9 MHz would exceed the request; even only
    assert flashrom.divisor(1) == 60_000
    assert flashrom.divisor(None) == 4
    assert (
        flashrom.programmer("UP000001", 6000, True)
        == "ft2232_spi:type=uniprog,serial=UP000001,divisor=10,gpiol2=H"
    )


def test_arguments() -> None:
    args = flashrom.arguments("program", "UP000001", Path("a.bin"), 6000, verify=False)
    assert args[-3:] == ["-w", "a.bin", "-n"]
    assert flashrom.arguments("unprotect", "")[-2:] == ["--wp-disable", "--wp-range=0,0"]
    assert flashrom.arguments("identify", "", chip="W25Q80.V")[2:4] == ["-c", "W25Q80.V"]


def test_parser() -> None:
    parser = flashrom.FlashromParser()
    assert parser.feed('Found Winbond flash chip "W25Q80.V" (1024 kB, SPI) on ft2232_spi.') is None
    assert parser.feed("Erasing and writing flash chip...") == 0.2
    assert parser.feed("Verifying flash...") == 0.8
    assert parser.feed("VERIFIED.") == 1.0
    assert parser.info and not parser.error
    multi = flashrom.FlashromParser()
    multi.feed(
        'Multiple flash chip definitions match the detected chip(s): "MX25L6405", "MX25L6405D"'
    )
    assert multi.candidates == ["MX25L6405", "MX25L6405D"] and "kilka" in multi.error


def test_patch_matches_pins() -> None:
    patch = PATCH.read_text(encoding="utf-8")
    added = "\n".join(line[1:] for line in patch.splitlines() if line.startswith("+"))
    values = dict(
        re.findall(r"\b(aux_bits|pindir|aux_bits_high|pindir_high) = (0x[0-9a-f]+);", added)
    )
    low_on = pins.DIO_DIR | pins.J1P3_DIR
    assert int(values["aux_bits"], 16) == low_on
    assert int(values["pindir"], 16) == 0x0B | low_on | pins.I2C_EN  # GPIOL2 left free
    assert int(values["aux_bits_high"], 16) == pins.LED_ACT >> 8
    assert int(values["pindir_high"], 16) == pins.CONTROL_OUT >> 8
    assert "#define UNIPROG_VID\t\t0x1209" in added and "#define UNIPROG_PID\t\t0x0001" in added


def test_tool_spec_with_fake() -> None:
    info = locate.find_tool("flashrom", simulated=True)
    assert info is not None and info.version == (1, 8, 0) and info.version_ok


@pytest.fixture
def window(qtbot):  # type: ignore[no-untyped-def]
    win = MainWindow(PROFILES, Settings(), simulated=True, provider=SimProvider())
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    yield win
    win.shutdown()


def test_engine_choice_and_operations(qtbot, window, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    win = window
    page = win.operations_page
    win.target_panel.select("spi-nor", connector_id="tc2050")
    assert page.engine == "spi-builtin" and page.engine_box.isVisibleTo(page)
    page.engine_box.setCurrentIndex(page.engine_box.findData("flashrom"))
    page.engine_box.activated.emit(page.engine_box.currentIndex())
    assert page.engine == "flashrom" and "flashrom" in page.info.text()
    assert page.host_reset.isVisibleTo(page)
    set_vref(qtbot, win, True)
    image = tmp_path / "fw.bin"
    image.write_bytes(b"\x12" * 64)
    run(qtbot, win, "program", file=str(image))
    assert "zakończono pomyślnie" in win.statusBar().currentMessage()
    assert "VERIFIED." in win.log_page.visible_text()
    output = tmp_path / "dump.bin"
    run(qtbot, win, "read", output=output)
    assert output.stat().st_size == 1 << 20
    win.target_panel.select("i2c-24cxx", family_id="24c02", connector_id="soic8")
    win.target_panel.select("spi-nor", connector_id="tc2050")
    assert page.engine == "flashrom"  # remembered per profile
