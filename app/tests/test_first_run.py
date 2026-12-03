"""Dialog "Pierwsze uruchomienie" (doc/app/interfejs.md, 5)."""

from pathlib import Path

from test_bringup import make_window
from uniprog.core.events import DeviceState
from uniprog.hw.sim import SimProvider
from uniprog.storage import settings


def test_show_first_run_setting_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "settings.toml"
    s = settings.Settings()
    assert s.show_first_run
    s.show_first_run = False
    settings.save(s, path)
    assert not settings.load(path).show_first_run


def test_first_run_steps_follow_the_programmer(qtbot) -> None:  # type: ignore[no-untyped-def]
    provider = SimProvider()
    win = make_window(qtbot, provider)
    qtbot.waitUntil(lambda: provider.board.serial in win.eeprom_images, timeout=5000)
    qtbot.waitUntil(lambda: "detected" in win.settings.programmers.get(provider.board.serial, {}))
    dialog = win.open_first_run()
    driver, eeprom, test, board_variant, tools = dialog.refresh()
    assert (driver, eeprom, board_variant, tools) == (True, True, True, True)
    assert test is None  # optional, no saved test
    assert "bez R59" in dialog.state_labels[3].text()
    dialog.buttons[0].click()  # opens "Sterownik USB"
    dialog.show_on_start.setChecked(False)
    dialog.close()
    qtbot.waitUntil(lambda: win.first_run_dialog is None, timeout=5000)
    assert not win.settings.show_first_run
    win.shutdown()


def test_first_run_without_programmer(qtbot) -> None:  # type: ignore[no-untyped-def]
    provider = SimProvider()
    provider.connected = False
    win = make_window(qtbot, provider)
    dialog = win.open_first_run()
    assert dialog.refresh()[:4] == [None, None, None, None]
    dialog.close()
    win.shutdown()


def test_first_run_driver_missing(qtbot) -> None:  # type: ignore[no-untyped-def]
    provider = SimProvider()
    provider.driver_ok = False
    win = make_window(qtbot, provider)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.DRIVER_ERROR, timeout=5000)
    dialog = win.open_first_run()
    assert dialog.refresh()[0] is False
    assert "WinUSB" in dialog.state_labels[0].text()
    dialog.close()
    win.shutdown()
