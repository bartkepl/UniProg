"""EEPROM write from the program (WF-04, ADR 0017)."""

from pathlib import Path

import pytest

from test_bringup import make_window
from uniprog.core.device import DeviceService
from uniprog.core.events import DeviceState, EepromWritten
from uniprog.hw import ft_eeprom
from uniprog.hw.sim import SimProvider

from test_device import Recorder

# --- image helpers ----------------------------------------------------------------------


def test_serial_numbers() -> None:
    assert ft_eeprom.valid_serial("UP000002")
    assert not ft_eeprom.valid_serial("UP00002")
    assert not ft_eeprom.valid_serial("XX000002")
    assert ft_eeprom.next_serial([]) == "UP000001"
    assert ft_eeprom.next_serial(["UP000001", "UP000007", "1-2", ""]) == "UP000008"


def test_file_refusal() -> None:
    good = ft_eeprom.build_image("UP000003")
    assert ft_eeprom.file_refusal(good) == ""
    assert "256" in ft_eeprom.file_refusal(good[:128])
    assert "pusty" in ft_eeprom.file_refusal(b"\xff" * 256)
    bad_sum = bytearray(good)
    bad_sum[0x09] ^= 1
    assert "suma" in ft_eeprom.file_refusal(bytes(bad_sum))
    fixed = bytearray(good)
    fixed[0x8A] = 0
    fixed[-2:] = ft_eeprom.checksum(bytes(fixed[:-2])).to_bytes(2, "little")
    assert "0x5C" in ft_eeprom.file_refusal(bytes(fixed))


def test_changed_fields() -> None:
    old = ft_eeprom.build_image("UP000001")
    assert ft_eeprom.changed_fields(old, old) == []
    assert ft_eeprom.changed_fields(old, ft_eeprom.build_image("UP000002")) == ["Serial Number"]
    assert ft_eeprom.changed_fields(None, old) == ["cały obraz"]
    assert "Bajty nieopisane (0x5C, 0x5D, 0x8A)" in ft_eeprom.changed_fields(bytes(256), old)


# --- device service ---------------------------------------------------------------------


@pytest.fixture
def sim_service():  # type: ignore[no-untyped-def]
    provider = SimProvider()
    recorder = Recorder()
    svc = DeviceService(provider, recorder, poll_interval_s=0.02, detect_variant=False)
    svc.start()
    recorder.wait(lambda: svc.state is DeviceState.IDLE)
    yield svc, provider.board, recorder
    svc.stop()


def written(recorder: Recorder) -> EepromWritten:
    recorder.wait(lambda: bool(recorder.of(EepromWritten)))
    event = recorder.of(EepromWritten)[-1]
    assert isinstance(event, EepromWritten)
    return event


def test_write_with_backup_and_verification(sim_service, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    svc, board, recorder = sim_service
    old = board.eeprom
    image = ft_eeprom.build_image("UP000042")
    svc.write_eeprom(image, tmp_path / "backup")
    event = written(recorder)
    assert event.ok and event.data == image
    assert board.eeprom == image
    assert Path(event.backup).read_bytes() == old
    recorder.wait(lambda: svc.state is DeviceState.IDLE and not svc.busy)


def test_write_verification_failure(sim_service, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    svc, board, recorder = sim_service
    board.eeprom_write_error = True
    svc.write_eeprom(ft_eeprom.build_image("UP000042"), tmp_path)
    event = written(recorder)
    assert not event.ok and "0xFF" in event.message and event.backup
    recorder.wait(lambda: svc.state is DeviceState.IDLE and not svc.busy)


def test_write_refused_during_board_test(sim_service, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    svc, board, recorder = sim_service
    old = board.eeprom
    svc.testing = True
    svc.write_eeprom(ft_eeprom.build_image("UP000042"), tmp_path)
    event = written(recorder)
    assert not event.ok and "test" in event.message
    assert board.eeprom == old


def test_write_device_loss(sim_service, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    svc, board, recorder = sim_service
    board.lost = True
    svc.write_eeprom(ft_eeprom.build_image("UP000042"), tmp_path)
    assert not written(recorder).ok
    recorder.wait(lambda: svc.state is DeviceState.NONE and not svc.busy)


# --- GUI ----------------------------------------------------------------------------------


def test_dialog_writes_template_and_moves_settings(qtbot, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    provider = SimProvider()
    board = provider.board
    win = make_window(qtbot, provider)
    qtbot.waitUntil(lambda: board.serial in win.eeprom_images, timeout=5000)
    win.settings.programmer(board.serial)["variant"] = "r59"
    dialog = win.open_eeprom()
    assert dialog is not None
    qtbot.waitUntil(lambda: dialog.serial_edit.text() == board.serial, timeout=5000)
    asked: list[str] = []
    monkeypatch.setattr(dialog, "confirm", lambda text: asked.append(text) or True)
    dialog.serial_edit.setText("UP000123")
    assert dialog.write_template()
    assert "Serial Number" in asked[0]
    qtbot.waitUntil(lambda: "Zapis zgodny" in dialog.write_status.text(), timeout=5000)
    assert ft_eeprom.decode(board.eeprom).serial == "UP000123"
    assert win.settings.programmers["UP000123"]["variant"] == "r59"
    assert dialog.write_button.isEnabled()
    dialog.close()
    win.shutdown()


def test_dialog_checks_serial_and_file(qtbot, monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    provider = SimProvider()
    win = make_window(qtbot, provider)
    qtbot.waitUntil(lambda: provider.board.serial in win.eeprom_images, timeout=5000)
    dialog = win.open_eeprom()
    assert dialog is not None
    qtbot.waitUntil(dialog.write_button.isEnabled, timeout=5000)
    monkeypatch.setattr(dialog, "confirm", lambda text: True)
    dialog.serial_edit.setText("UP12")
    assert not dialog.write_template()
    assert "UP" in dialog.write_status.text()
    bad = tmp_path / "bad.bin"
    bad.write_bytes(b"\xff" * 256)
    assert not dialog.write_file(bad)
    assert "pusty" in dialog.write_status.text()
    good = tmp_path / "good.bin"
    good.write_bytes(ft_eeprom.build_image("UP000777"))
    assert dialog.write_file(good)
    qtbot.waitUntil(lambda: "Zapis zgodny" in dialog.write_status.text(), timeout=5000)
    assert provider.board.eeprom == good.read_bytes()
    dialog.close()
    win.shutdown()


def test_dialog_cancelled_confirmation_writes_nothing(qtbot, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    provider = SimProvider()
    old = provider.board.eeprom
    win = make_window(qtbot, provider)
    qtbot.waitUntil(lambda: provider.board.serial in win.eeprom_images, timeout=5000)
    dialog = win.open_eeprom()
    assert dialog is not None
    qtbot.waitUntil(dialog.write_button.isEnabled, timeout=5000)
    monkeypatch.setattr(dialog, "confirm", lambda text: False)
    assert not dialog.write_template()
    assert provider.board.eeprom == old and not dialog.writing
    dialog.close()
    win.shutdown()
