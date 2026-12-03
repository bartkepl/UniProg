"""openFPGALoader cable ``uniprog`` (ADR 0012, WF-31): patch, arguments, option."""

import re
from pathlib import Path

import pytest

from uniprog.core import operations
from uniprog.errors import ProfileError
from uniprog.targets import loader
from uniprog.tools import fpga

PROFILES, _ = loader.load_builtin()
GOWIN = next(p for p in PROFILES if p.id == "gowin-gw1n")
PATCHES = Path(__file__).resolve().parents[2] / "tools" / "openfpgaloader" / "patches"


def test_patch_matches_pins() -> None:
    patch = (PATCHES / "0001-cable-uniprog.patch").read_text(encoding="utf-8")
    added = [line for line in patch.splitlines() if line.startswith("+\t")]
    assert len(added) == 1
    match = re.search(
        r'"uniprog",\s+FTDI_SER\((0x[0-9A-Fa-f]+), (0x[0-9A-Fa-f]+), FTDI_INTF_A, '
        r"(0x[0-9A-Fa-f]+), (0x[0-9A-Fa-f]+), (0x[0-9A-Fa-f]+), (0x[0-9A-Fa-f]+)\)",
        added[0],
    )
    assert match is not None
    vid, pid, *layout = (int(v, 16) for v in match.groups())
    assert (vid, pid) == (0x1209, 0x0001)
    assert tuple(layout) == fpga.uniprog_cable_bytes()


def test_arguments_and_checks() -> None:
    request = operations.OperationRequest(
        GOWIN, GOWIN.family("gw1n-9c"), "tc2050", "openfpgaloader", "identify", jtagsel=True
    )
    job = operations.build_job(request, lambda name: None)
    assert job.uses_tool
    assert fpga.arguments("identify", "UP000001", cable=fpga.CABLE_UNIPROG)[:2] == [
        "-c",
        "uniprog",
    ]
    stm32 = next(p for p in PROFILES if p.id == "stm32-swd")
    wrong = operations.OperationRequest(
        stm32, stm32.family("l4"), "tc2050", "openocd", "identify", jtagsel=True
    )
    with pytest.raises(ProfileError, match="JTAGSEL_N"):
        operations.build_job(wrong, lambda name: None)


def test_parser_explains_missing_cable() -> None:
    parser = fpga.FpgaParser()
    parser.feed("error : uniprog not found")
    assert "menedżera narzędzi" in parser.error


def test_operations_page_option(qtbot) -> None:  # type: ignore[no-untyped-def]
    from uniprog.core.events import DeviceState
    from uniprog.gui.main_window import MainWindow
    from uniprog.hw.sim import SimProvider
    from uniprog.storage.settings import Settings

    win = MainWindow(PROFILES, Settings(), simulated=True, provider=SimProvider())
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    page = win.operations_page
    win.target_panel.select("gowin-gw1n", family_id="gw1n-9c", connector_id="tc2050")
    assert page.jtagsel.isVisibleTo(page)
    page.jtagsel.setChecked(True)
    assert page.build_request("identify").jtagsel
    assert page.values()["jtagsel"] is True
    win.target_panel.select("stm32-swd", family_id="l4", connector_id="tc2050")
    assert not page.jtagsel.isVisibleTo(page)
    assert not page.build_request("identify").jtagsel
    win.shutdown()
