"""RFC 2217 bridge and esptool (ADR 0016, step U-4)."""

import hashlib
import json
import time
from pathlib import Path

import pytest
import serial

from test_gui_operations import run, set_vref
from uniprog.core.events import DeviceState
from uniprog.core.uart_bridge import BridgeSerial, Rfc2217Bridge
from uniprog.core.uart_entry import UartLink
from uniprog.gui import texts
from uniprog.gui.main_window import MainWindow
from uniprog.hw import pins
from uniprog.hw.sim import SimBoard, SimProvider
from uniprog.hw.sim_memories import SimEspRom
from uniprog.storage.settings import Settings
from uniprog.targets import loader
from uniprog.tools import esptool, locate, manager

from test_manager import FakeHttp, make_zip

PROFILES, _ = loader.load_builtin()


def test_auto_reset_truth_table() -> None:
    serial_side = BridgeSerial(UartLink(SimBoard(), 115_200))
    states = {}
    for rts in (False, True):
        for dtr in (False, True):
            serial_side.rts, serial_side.dtr = rts, dtr
            states[(rts, dtr)] = serial_side.target_state()
    assert states == {
        (False, False): (False, None),
        (True, False): (True, None),
        (False, True): (False, False),
        (True, True): (False, None),
    }


@pytest.fixture
def bridge():  # type: ignore[no-untyped-def]
    board = SimBoard()
    board.r59 = True
    board.uart_loopback = True
    board.set_input(pins.VREF_OK, True)
    target = SimEspRom()
    board.uart_target = target
    link = UartLink(board, 115_200)
    server = Rfc2217Bridge(link)
    server.start()
    yield server, link, target
    server.stop()
    link.close()


def test_bridge_data_baud_and_reset_sequence(bridge) -> None:  # type: ignore[no-untyped-def]
    server, link, target = bridge
    client = serial.serial_for_url(esptool.port_url(server.port), baudrate=115_200, timeout=1)
    try:
        client.write(b"hello")
        assert client.read(5) == b"hello"  # loopback jumper, opening left the lines idle
        assert server.serial.changes == [] and server.connected
        client.baudrate = 57_600
        time.sleep(0.2)
        assert link.baudrate == 57_600
        # esptool ClassicReset: RTS, both, DTR, none; the passing "both" state is skipped.
        client.dtr, client.rts = False, True
        time.sleep(0.1)
        client.dtr, client.rts = True, False
        time.sleep(0.05)
        client.dtr = False
        time.sleep(0.25)
        assert server.serial.changes == [(True, None), (False, False), (False, None)]
        assert target.boot_modes == ["download"]
    finally:
        client.close()


def test_bridge_refuses_busy_port(bridge) -> None:  # type: ignore[no-untyped-def]
    server, link, _ = bridge
    with pytest.raises(Exception, match="zajęty"):
        Rfc2217Bridge(link, server.port)


def test_arguments_and_parser() -> None:
    args = esptool.arguments("program", 4000, 460_800, Path("fw.bin"), 0x10000)
    assert args[:4] == ["--chip", "auto", "--port", "rfc2217://127.0.0.1:4000"]
    assert args[-3:] == ["write-flash", "0x10000", "fw.bin"]
    assert "default-reset" in args and "hard-reset" in args
    manual = esptool.arguments("identify", 4000, 115_200, reset_lines=False)
    assert manual[manual.index("--before") + 1] == "no-reset" and manual[-1] == "flash-id"
    assert esptool.arguments("read", 1, 115_200, Path("o.bin"))[-4:] == [
        "read-flash",
        "0",
        "ALL",
        "o.bin",
    ]
    parser = esptool.EsptoolParser()
    assert parser.feed("Chip type:          ESP32-C3 (QFN32) (revision v0.4)") is None
    assert parser.feed("Writing at 0x00010000 [=====>   ] 50.0% 2048/4096 bytes...") == 0.475
    assert parser.feed("Hash of data verified.") == 1.0
    assert parser.info == ["Chip type:          ESP32-C3 (QFN32) (revision v0.4)"]
    failed = esptool.EsptoolParser()
    failed.feed("A fatal error occurred: Failed to connect to ESP32: No serial data received.")
    assert failed.error.startswith("Failed to connect") and "GPIO0" in failed.error


def test_release_with_api_digest(monkeypatch: pytest.MonkeyPatch) -> None:
    archive = make_zip({"esptool-windows-amd64/esptool.exe": b"exe"})
    name = "esptool-v5.7.0-windows-amd64.zip"
    url = "https://example/esptool.zip"
    release = {
        "tag_name": "v5.7.0",
        "assets": [
            {"name": "esptool-v5.7.0-linux-amd64.tar.gz", "browser_download_url": "x"},
            {
                "name": name,
                "browser_download_url": url,
                "digest": "sha256:" + hashlib.sha256(archive).hexdigest(),
            },
        ],
    }
    api = "https://api.github.com/repos/espressif/esptool/releases/latest"
    http = FakeHttp({api: json.dumps(release).encode(), url: archive})
    found = manager.latest_release("esptool", http)
    assert found is not None and found.version == "5.7.0" and found.sha256
    monkeypatch.setattr(locate, "probe_version", lambda spec, command: (5, 7, 0))
    item = manager.install(found, http)
    assert item.active and item.executable.name == "esptool.exe"
    bad = manager.Release("esptool", "5.7.0", url, "", name, "0" * 64)
    with pytest.raises(Exception, match="SHA-256"):
        manager.install(bad, http)


def test_tool_spec_with_fake() -> None:
    info = locate.find_tool("esptool", simulated=True)
    assert info is not None and info.version == (5, 7, 0) and info.version_ok


# --- through the GUI --------------------------------------------------------------------


@pytest.fixture(params=[True, False], ids=["hardware", "software"])
def window(request, qtbot):  # type: ignore[no-untyped-def]
    provider = SimProvider()
    provider.board.r59 = request.param
    target = SimEspRom()
    provider.board.uart_target = target
    win = MainWindow(PROFILES, Settings(), simulated=True, provider=provider)
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    yield win, target
    win.shutdown()


def test_esptool_operations(qtbot, window, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    win, target = window
    page = win.operations_page
    win.target_panel.select("esp-rom", connector_id="tc2050")
    assert page.engine == "esptool" and page.address_edit.isVisibleTo(page)
    set_vref(qtbot, win, True)
    run(qtbot, win, "identify")
    text = win.log_page.visible_text()
    assert "zakończono pomyślnie" in win.statusBar().currentMessage(), text
    assert "rfc2217://127.0.0.1:" in text and "ESP32-C3" in text
    assert target.boot_modes[0] == "download" and target.boot_modes[-1] == "app"
    image = tmp_path / "fw.bin"
    image.write_bytes(b"\x00" * 3072)
    run(qtbot, win, "program", file=str(image), address="0x10000")
    assert "Hash of data verified." in win.log_page.visible_text()
    assert win.device_state is DeviceState.IDLE


def test_esptool_without_lines_fails_to_connect(qtbot) -> None:  # type: ignore[no-untyped-def]
    provider = SimProvider()
    provider.board.r59 = True
    provider.board.uart_target = SimEspRom()  # application running, nobody presses BOOT
    win = MainWindow(PROFILES, Settings(), simulated=True, provider=provider)
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    try:
        win.target_panel.select("esp-rom", connector_id="tc2030")
        set_vref(qtbot, win, True)
        run(qtbot, win, "identify")
        text = win.log_page.visible_text()
        assert "bez linii sterujących" in text and "Failed to connect" in text
        assert "zakończono pomyślnie" not in win.statusBar().currentMessage()
    finally:
        win.shutdown()


def test_bridge_session_from_menu(qtbot) -> None:  # type: ignore[no-untyped-def]
    provider = SimProvider()
    provider.board.r59 = True
    provider.board.uart_loopback = True
    win = MainWindow(PROFILES, Settings(), simulated=True, provider=provider)
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    try:
        dialog = win.open_bridge()
        assert dialog is not None
        dialog.port.setValue(47_217)
        dialog.toggle()
        qtbot.waitUntil(lambda: dialog.status.text() != texts.BRIDGE_STOPPED, timeout=3000)
        assert not dialog.is_open and "VREF" in dialog.status.text()  # BL-1
        set_vref(qtbot, win, True)
        dialog.toggle()
        qtbot.waitUntil(lambda: dialog.is_open, timeout=3000)
        assert dialog.url.text() == "rfc2217://127.0.0.1:47217" and win.device.bridge_open
        client = serial.serial_for_url(dialog.url.text(), baudrate=115_200, timeout=1)
        try:
            client.write(b"ping")
            assert client.read(4) == b"ping"
        finally:
            client.close()
        dialog.toggle()
        qtbot.waitUntil(lambda: not dialog.is_open, timeout=3000)
        qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=3000)
        assert texts.BRIDGE_STOPPED in win.log_page.visible_text()
    finally:
        win.shutdown()
