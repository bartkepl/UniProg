"""UART frame formats, entry sequences and the STM32 bootloader (ADR 0016, U-3; AN3155)."""

from pathlib import Path

import pytest

from test_gui_operations import run, set_vref
from uniprog.core.events import DeviceState
from uniprog.core.operations import OperationRequest, build_job
from uniprog.core.uart_entry import SEQUENCES, UartLink, control_word
from uniprog.errors import ProfileError
from uniprog.gui.main_window import MainWindow
from uniprog.hw import pins
from uniprog.hw.sim import SimBoard, SimProvider
from uniprog.hw.sim_memories import SimStm32Boot
from uniprog.hw.uart import LineFormat, parse_format, soft
from uniprog.memories import stm32_boot
from uniprog.storage.settings import Settings
from uniprog.targets import loader

PROFILES, _ = loader.load_builtin()
E1 = LineFormat("E", 1)


def test_line_format() -> None:
    assert str(parse_format("8E2")) == "8E2" and parse_format("8E2").bits == 12
    assert LineFormat().bits == 10
    assert E1.parity_bit(0x01) == 1 and E1.parity_bit(0x03) == 0
    assert LineFormat("O", 1).parity_bit(0x03) == 1
    with pytest.raises(ValueError):
        parse_format("7N1")


@pytest.mark.parametrize("line", [E1, LineFormat("E", 2), LineFormat("O", 1)])
def test_soft_codec_with_parity(line: LineFormat) -> None:
    data = bytes(range(256))
    idle = bytes([soft.RX]) * 4  # the decoder starts on a falling edge
    samples = idle + soft.Encoder(4, tx=soft.RX, line=line).encode(data)
    decoder = soft.Decoder(4, line=line)
    assert decoder.feed(samples) == data
    assert decoder.parity_errors == 0 and decoder.framing_errors == 0


def test_soft_decoder_drops_parity_errors() -> None:
    odd = soft.Encoder(4, tx=soft.RX, line=LineFormat("O", 1))
    wrong = bytes([soft.RX]) * 4 + odd.encode(b"\x01\x03")
    decoder = soft.Decoder(4, line=E1)
    assert decoder.feed(wrong) == b"" and decoder.parity_errors == 2


def test_entry_sequence_drives_reset_and_aux() -> None:
    board = SimBoard()
    target = SimStm32Boot(boot=False)
    board.uart_target = target
    slept: list[float] = []
    link = UartLink(board, 115_200, E1, sleep=slept.append)
    link.enter(SEQUENCES["stm32-boot0"])
    assert target.mode == "bootloader" and target.resets == 1
    assert slept == [0.02, 0.08]
    written = [v for v, m in board.lines.history if m & pins.AUX_DATA]
    assert control_word(True, True) in written and control_word(False, True) in written
    # Released: GPIO session closed, lines back to the resistor default, port opens.
    assert not board.is_open and link.held == (False, None)
    link.port.write(b"")
    assert board.uart is not None
    link.close()
    assert not board.is_open


def test_reset_sequence_starts_application() -> None:
    board = SimBoard()
    target = SimStm32Boot(boot=False)
    board.uart_target = target
    link = UartLink(board, 115_200, E1, sleep=lambda _s: None)
    link.enter(SEQUENCES["stm32-boot0"])
    link.enter(SEQUENCES["reset"])
    assert target.mode == "app" and target.resets == 2
    link.close()


def test_bootloader_protocol_errors() -> None:
    target = SimStm32Boot(boot=False)  # application running: no answers

    class Port:
        def write(self, data: bytes) -> None:
            self.answer = target.receive(data)

        def read(self, size: int, timeout_s: float) -> bytes:
            return self.answer[:size]

        def purge(self) -> None:
            self.answer = b""

    boot = stm32_boot.Stm32Bootloader(Port(), sleep=lambda _s: None)
    with pytest.raises(Exception, match="nie odpowiada"):
        boot.connect()
    target.mode = "bootloader"
    boot.connect()
    with pytest.raises(Exception, match="NACK"):
        boot.read(0x2000_0000, 4)  # outside the simulated memory
    assert stm32_boot.describe(0x468) == "STM32G431/441" and stm32_boot.describe(1) == "PID 0x001"


# --- through the GUI and the device service ---------------------------------------------


def _window(qtbot, r59: bool, target: SimStm32Boot):  # type: ignore[no-untyped-def]
    provider = SimProvider()
    provider.board.r59 = r59
    provider.board.uart_target = target
    win = MainWindow(PROFILES, Settings(), simulated=True, provider=provider)
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    return win, provider.board


@pytest.fixture(params=[True, False], ids=["hardware", "software"])
def window(request, qtbot):  # type: ignore[no-untyped-def]
    target = SimStm32Boot(pid=0x468, flash_kib=16, boot=False)
    win, board = _window(qtbot, request.param, target)
    yield win, board, target
    win.shutdown()


def test_identify_program_read(qtbot, window, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    win, board, target = window
    page = win.operations_page
    win.target_panel.select("stm32-uart", family_id="g4", connector_id="tc2050")
    assert page.engine == "stm32-uart" and page.baud.isVisibleTo(page)
    assert page.entry.isVisibleTo(page) and not page.speed.isVisibleTo(page)
    assert page.baud.currentData() == 115_200
    set_vref(qtbot, win, True)
    run(qtbot, win, "identify", baudrate=57_600)
    text = win.log_page.visible_text()
    assert "STM32G431/441" in text and "16 KiB" in text, text
    software = not board.r59
    assert ("transport programowy" in text) == software
    image = tmp_path / "fw.bin"
    firmware = bytes(range(256)) * 3 + b"\x5a" * 7
    image.write_bytes(firmware)
    run(qtbot, win, "program", file=str(image))
    assert "zakończono pomyślnie" in win.statusBar().currentMessage(), win.log_page.visible_text()
    assert bytes(target.flash[: len(firmware)]) == firmware
    assert target.mode == "app" and target.resets >= 2  # reset after programming
    output = tmp_path / "dump.bin"
    run(qtbot, win, "read", output=output)
    assert output.read_bytes()[: len(firmware)] == firmware
    assert output.stat().st_size == 16 * 1024
    assert board.lines.value & pins.CONTROL_OUT == pins.resistor_default() & pins.CONTROL_OUT
    assert win.device_state is DeviceState.IDLE


def test_verify_mismatch_and_erase(qtbot, window, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    win, _, target = window
    win.target_panel.select("stm32-uart", family_id="g4", connector_id="tc2050")
    set_vref(qtbot, win, True)
    target.flash[0:4] = b"\x00\x01\x02\x03"
    image = tmp_path / "fw.bin"
    image.write_bytes(b"\x00\x01\x02\x04")
    run(qtbot, win, "verify", file=str(image))
    assert "0x08000003" in win.log_page.visible_text()
    run(qtbot, win, "erase")
    assert bytes(target.flash[:4]) == b"\xff" * 4


def test_without_lines_the_user_starts_the_bootloader(qtbot) -> None:  # type: ignore[no-untyped-def]
    target = SimStm32Boot(boot=False)
    win, _ = _window(qtbot, True, target)
    try:
        win.target_panel.select("stm32-uart", family_id="l4", connector_id="tc2030")
        page = win.operations_page
        assert not page.entry.isVisibleTo(page)
        set_vref(qtbot, win, True)
        run(qtbot, win, "identify")
        assert "nie odpowiada" in win.log_page.visible_text()
        target.mode = "bootloader"  # BOOT0 jumper and reset button
        run(qtbot, win, "identify")
        assert "STM32L43x/44x" in win.log_page.visible_text()
        run(qtbot, win, "reset")  # GO to the flash base without reset lines
        assert target.mode == "app" and target.started_at == 0x08000000
    finally:
        win.shutdown()


def test_software_transport_refuses_high_baud() -> None:
    profile = next(p for p in PROFILES if p.id == "stm32-uart")
    request = OperationRequest(
        profile, profile.family("l4"), "tc2050", "stm32-uart", "identify", baudrate=460_800
    )
    assert build_job(request, lambda _name: None).bus == "uart"
    request.uart_software = True
    with pytest.raises(ProfileError, match="115200"):
        build_job(request, lambda _name: None)
