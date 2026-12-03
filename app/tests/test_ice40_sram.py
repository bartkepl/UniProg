"""iCE40 SRAM load over SPI slave configuration (WF-43)."""

from pathlib import Path

import pytest

from test_gui_operations import run, set_vref
from uniprog.core.events import DeviceState
from uniprog.gui.main_window import MainWindow
from uniprog.hw import pins
from uniprog.hw.sim import SimProvider
from uniprog.hw.sim_memories import SimIce40
from uniprog.storage.settings import Settings
from uniprog.targets import loader

PROFILES, _ = loader.load_builtin()
BITSTREAM = b"\xff\x00\x00\xff" + SimIce40.SYNC + bytes(range(256)) * 8 + b"\x01\x06"


@pytest.fixture
def window(qtbot):  # type: ignore[no-untyped-def]
    provider = SimProvider()
    provider.board.ice40 = SimIce40()
    win = MainWindow(PROFILES, Settings(), simulated=True, provider=provider)
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    yield win, provider
    win.shutdown()


def test_sram_load_sequence(qtbot, window, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    win, provider = window
    board = provider.board
    path = tmp_path / "design.bin"
    path.write_bytes(BITSTREAM)
    win.target_panel.select("ice40-spi", connector_id="tc2050")
    set_vref(qtbot, win, True)
    run(qtbot, win, "load-sram", file=str(path))
    assert "zakończono pomyślnie" in win.statusBar().currentMessage()
    fpga = board.ice40
    assert fpga is not None and fpga.cdone and fpga.mode == "slave"
    assert fpga.loaded.startswith(SimIce40.SYNC) and fpga.loaded.endswith(b"\x01\x06")
    # CRESET_B was asserted (RST10_DIR = 1) and released; the session ends in DEFAULT.
    resets = [v & pins.RST10_DIR for v, m in board.lines.history if m & pins.RST10_DIR]
    assert pins.RST10_DIR in resets and resets[-1] == 0
    assert board.lines.value & pins.CONTROL_OUT == pins.DEFAULT
    assert "CDONE = 1" in win.log_page.visible_text()


def test_sram_load_without_cdone(qtbot, window, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    path = tmp_path / "junk.bin"
    path.write_bytes(b"\x12" * 300)  # no synchronisation word
    win.target_panel.select("ice40-spi", connector_id="tc2050")
    set_vref(qtbot, win, True)
    run(qtbot, win, "load-sram", file=str(path))
    assert "CDONE" in win.log_page.visible_text()
    assert "zakończono pomyślnie" not in win.statusBar().currentMessage()


def test_model_requires_slave_selection() -> None:
    fpga = SimIce40()
    fpga.creset(low=True, ss_low=False)
    fpga.creset(low=False, ss_low=False)  # SS_B high at release: master mode (own flash)
    fpga.frame(SimIce40.SYNC + bytes(8), stop=True)
    assert fpga.mode == "master" and not fpga.cdone
