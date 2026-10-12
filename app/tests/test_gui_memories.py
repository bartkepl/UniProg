"""Memory operations in the GUI and the hex view (WF-50, WF-55, WF-42)."""

from pathlib import Path

import pytest

from uniprog.core.events import DeviceState
from uniprog.gui.dialogs.hex_dialog import HexDialog
from uniprog.gui.main_window import MainWindow
from uniprog.hw import pins
from uniprog.hw.sim import SimProvider
from uniprog.storage.settings import Settings
from uniprog.targets import loader

PROFILES, _ = loader.load_builtin()


@pytest.fixture
def window(qtbot):  # type: ignore[no-untyped-def]
    provider = SimProvider()
    win = MainWindow(PROFILES, Settings(), simulated=True, provider=provider)
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    yield win, provider
    for dialog in list(win.hex_dialogs):
        dialog.close()
    win.shutdown()


def run(qtbot, win: MainWindow, operation: str) -> None:  # type: ignore[no-untyped-def]
    assert win.run_operation(win.operations_page.build_request(operation))
    qtbot.waitUntil(lambda: not win.busy, timeout=15000)


def test_i2c_read_opens_hex_view(qtbot, window, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    win, provider = window
    memory = provider.board.i2c_devices[0]
    memory.data[0x10:0x14] = b"UNIP"
    win.target_panel.select("i2c-24cxx", family_id="24c02", connector_id="soic8")
    run(qtbot, win, "read")
    assert "pomyślnie" in win.statusBar().currentMessage()
    assert len(win.hex_dialogs) == 1
    dialog = win.hex_dialogs[0]
    assert dialog.data[0x10:0x14] == b"UNIP"
    reference = tmp_path / "ref.bin"
    reference.write_bytes(bytes(dialog.data[:0x10]) + b"XXXX")
    assert dialog.compare_with(reference) == 4
    assert dialog.ranges[0].start == 0x10 and dialog.next_button.isEnabled()


def test_i2c_blocked_with_tag_connect(qtbot, window) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    win.target_panel.select("i2c-24cxx", family_id="24c02", connector_id="soic8")
    assert win.operations_page.buttons["scan"].isEnabled()
    win.set_sim_input(pins.VREF_OK, True)
    qtbot.waitUntil(lambda: not win.operations_page.buttons["scan"].isEnabled())
    assert "Tag-Connect" in win.operations_page.reason.text()


def test_i2c_scan_shows_addresses(qtbot, window) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    win.target_panel.select("i2c-24cxx", family_id="24c02", connector_id="soic8")
    run(qtbot, win, "scan")
    assert win.scan_box is not None and "0x50" in win.scan_box.text()
    win.scan_box.close()


def test_spi_host_reset_option_visibility(qtbot, window) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    form = win.operations_page.form
    win.target_panel.select("spi-nor", connector_id="tc2030")
    assert not form.isRowVisible(win.operations_page.host_reset)
    win.target_panel.select("spi-nor", connector_id="tc2050")
    assert form.isRowVisible(win.operations_page.host_reset)
    assert not form.isRowVisible(win.operations_page.address_edit)


def test_spi_identify_and_read(qtbot, window) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    win.target_panel.select("spi-nor", connector_id="tc2050")
    win.set_sim_input(pins.VREF_OK, True)
    qtbot.waitUntil(lambda: win.operations_page.buttons["identify"].isEnabled())
    run(qtbot, win, "identify")
    assert "Winbond" in win.log_page.visible_text()
    run(qtbot, win, "read")
    assert len(win.hex_dialogs[-1].data) == 1 << 20


def test_hex_view_large_data(qtbot) -> None:  # type: ignore[no-untyped-def]
    dialog = HexDialog("test", bytes(range(256)) * 4096)
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.view.show_address(0xFFF00)
    assert not dialog.grab().isNull()
    assert dialog.view.verticalScrollBar().value() > 0
