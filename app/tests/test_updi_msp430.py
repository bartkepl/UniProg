"""AVR UPDI and the MSP430 FRAM bootloader over the programmer UART (ADR 0016, step U-5)."""

from pathlib import Path

import pytest

from test_gui_operations import run, set_vref
from uniprog.core.events import DeviceState
from uniprog.core.uart_entry import SEQUENCES, UartLink
from uniprog.gui.main_window import MainWindow
from uniprog.hw import pins
from uniprog.hw.sim import SimBoard, SimProvider
from uniprog.hw.sim_memories import SimMsp430Bsl, SimUpdi
from uniprog.memories import hexfile, msp430_bsl, updi
from uniprog.storage.settings import Settings
from uniprog.targets import loader

PROFILES, _ = loader.load_builtin()


# --- drivers ----------------------------------------------------------------------------


@pytest.mark.parametrize("r59", [True, False], ids=["hardware", "software"])
def test_updi_driver(r59: bool) -> None:
    board = SimBoard()
    board.r59 = r59
    board.set_input(pins.VREF_OK, True)
    target = SimUpdi()
    board.uart_target = target
    link = UartLink(board, 115_200, updi.LINE, software=not r59, sleep=lambda _s: None)
    dev = updi.Updi(link, 115_200, sleep=lambda _s: None)
    try:
        assert dev.connect().startswith("tinyAVR")
        dev.enter_programming()
        assert updi.describe(dev.signature()) == "ATtiny1616"
        dev.write_page(0x8000, bytes(range(64)))
        assert dev.read(0x8000, 64) == bytes(range(64))
        dev.leave()
        assert not target.enabled
    finally:
        link.close()


def test_updi_without_echo_reports_wiring() -> None:
    class Port:
        def write(self, data: bytes) -> None:
            pass

        def read(self, size: int, timeout_s: float) -> bytes:
            return b""

        def purge(self) -> None:
            pass

    class Link:
        port = Port()

        def set_baudrate(self, baudrate: int) -> int:
            return baudrate

    with pytest.raises(Exception, match="echa"):
        updi.Updi(Link(), 115_200).connect()  # type: ignore[arg-type]


def test_bsl_packets_match_slau550_examples() -> None:
    assert msp430_bsl.packet(bytes([0x15])).hex() == "8001001564a3"  # 4.1.5.3
    assert msp430_bsl.packet(bytes([0x19])).hex() == "80010019e862"  # 4.1.5.7
    write = bytes.fromhex("10000001") + bytes.fromhex("10325476")
    assert msp430_bsl.packet(write)[-2:].hex() == "93ca"  # 4.1.5.1
    blank = msp430_bsl.packet(bytes([0x11]) + msp430_bsl.BLANK_PASSWORD)
    assert blank[-2:].hex() == "9ee6"  # 4.1.5.2
    assert msp430_bsl.describe_version(bytes.fromhex("000734b2")).endswith("API FRAM)")


def test_ti_txt() -> None:
    image = hexfile.parse_ti_txt("@4400\n01 02\n03\n@FFFE\n00 44\nq\n")
    assert image.base == 0x4400 and image.data[:3] == b"\x01\x02\x03"
    assert image.data[-2:] == b"\x00\x44" and len(image.data) == 0x10000 - 0x4400
    with pytest.raises(Exception, match="TI-TXT"):
        hexfile.parse_ti_txt("01 02\n")


def test_bsl_entry_sequence() -> None:
    board = SimBoard()
    board.set_input(pins.VREF_OK, True)
    target = SimMsp430Bsl()
    board.uart_target = target
    link = UartLink(board, 9600, msp430_bsl.LINE, sleep=lambda _s: None)
    link.enter(SEQUENCES["reset"])
    assert target.mode == "app"
    link.enter(SEQUENCES["msp430-bsl"])
    assert target.mode == "bsl" and target.resets == 2
    link.close()


# --- through the GUI --------------------------------------------------------------------


def _window(qtbot, r59: bool, target):  # type: ignore[no-untyped-def]
    provider = SimProvider()
    provider.board.r59 = r59
    provider.board.uart_target = target
    win = MainWindow(PROFILES, Settings(), simulated=True, provider=provider)
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    return win


def _ok(win: MainWindow) -> bool:
    return "zakończono pomyślnie" in win.statusBar().currentMessage()


@pytest.mark.parametrize("r59", [True, False], ids=["hardware", "software"])
def test_updi_operations(qtbot, r59: bool, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    target = SimUpdi(locked=True)
    win = _window(qtbot, r59, target)
    try:
        page = win.operations_page
        win.target_panel.select("avr-updi", family_id="tiny-16k", connector_id="tc2030")
        assert page.engine == "updi" and page.baud.currentData() == 115_200
        set_vref(qtbot, win, True)
        run(qtbot, win, "identify")
        assert "zablokowany" in win.log_page.visible_text() and not _ok(win)
        firmware = bytes(range(200))
        image = tmp_path / "fw.hex"
        image.write_text(hexfile.to_hex(firmware), encoding="ascii")
        run(qtbot, win, "program", file=str(image))
        text = win.log_page.visible_text()
        assert _ok(win) and "ATtiny1616" in text and "Weryfikacja OK" in text, text
        assert bytes(target.flash[:200]) == firmware and not target.locked
        assert target.erases == 1 and not target.enabled  # UPDI disabled after the job
        output = tmp_path / "dump.bin"
        run(qtbot, win, "read", output=output)
        assert output.read_bytes()[:200] == firmware and output.stat().st_size == 16384
        target.flash[5] = 0
        run(qtbot, win, "verify", file=str(image))
        assert "0x8005" in win.log_page.visible_text() and not _ok(win)
        run(qtbot, win, "erase")
        assert _ok(win) and target.flash[:200] == b"\xff" * 200
    finally:
        win.shutdown()


def _ti_txt(path: Path, code: bytes, reset_vector: int = 0x4400) -> bytes:
    vectors = bytes(range(0xA0, 0xBE)) + reset_vector.to_bytes(2, "little")
    lines = ["@4400", " ".join(f"{b:02X}" for b in code), "@FFE0"]
    lines += [" ".join(f"{b:02X}" for b in vectors), "q"]
    path.write_text("\n".join(lines) + "\n", encoding="ascii")
    return vectors


@pytest.mark.parametrize("family", ["fr5", "fr2"])
def test_msp430_operations(qtbot, family: str, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    target = SimMsp430Bsl(family=family)
    target.fram[-32:] = bytes(range(32))  # an unknown program: vectors = password
    win = _window(qtbot, True, target)
    try:
        page = win.operations_page
        win.target_panel.select("msp430-bsl", family_id="fr5x", connector_id="tc2050")
        assert page.engine == "msp430-bsl" and page.baud.currentData() == 9600
        assert page.entry.isVisibleTo(page)
        set_vref(qtbot, win, True)
        run(qtbot, win, "identify")
        assert _ok(win) and "chronione hasłem" in win.log_page.visible_text()
        assert target.erases == 0  # identification sends no password
        image = tmp_path / "fw.txt"
        code = bytes(range(1, 101))
        vectors = _ti_txt(image, code)
        run(qtbot, win, "program", file=str(image))
        text = win.log_page.visible_text()
        assert _ok(win) and "Weryfikacja OK" in text, text
        assert bytes(target.fram[:100]) == code and bytes(target.fram[-32:]) == vectors
        assert target.mode == "app" and target.erases == 1
        run(qtbot, win, "verify", file=str(image))
        assert _ok(win) and target.erases == 1
        other = tmp_path / "other.txt"
        _ti_txt(other, code, reset_vector=0x4500)
        run(qtbot, win, "verify", file=str(other))
        assert not _ok(win) and target.erases == 2  # wrong password: the BSL erased FRAM
        assert "odrzucił hasło" in win.log_page.visible_text()
        run(qtbot, win, "erase")
        assert _ok(win) and target.erases == 3
    finally:
        win.shutdown()


def test_msp430_without_lines(qtbot, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    target = SimMsp430Bsl(family="fr2", fram_base=0x8000)
    win = _window(qtbot, False, target)
    try:
        win.target_panel.select("msp430-bsl", family_id="fr2x", connector_id="tc2030")
        set_vref(qtbot, win, True)
        run(qtbot, win, "identify")
        assert "nie odpowiada" in win.log_page.visible_text()
        target.mode = "bsl"  # blank FR2xx: an empty reset vector starts the BSL
        image = tmp_path / "fw.txt"
        image.write_text("@8000\n11 22 33\n@FFFE\n00 80\nq\n", encoding="ascii")
        run(qtbot, win, "program", file=str(image))
        assert _ok(win), win.log_page.visible_text()
        assert target.mode == "app" and target.started_at == 0x8000  # Load PC
        run(qtbot, win, "reset")
        assert "10-pin" in win.log_page.visible_text()
    finally:
        win.shutdown()
