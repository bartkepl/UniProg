"""Main window, target panel and the "Podłączenie" tab (WF-10 - WF-14, WF-70 - WF-73)."""

from pathlib import Path

import pytest
from PySide6.QtCore import QPointF

from uniprog.gui.main_window import MainWindow
from uniprog.storage import presets
from uniprog.storage import settings as settings_store
from uniprog.storage.settings import Settings
from uniprog.targets import loader
from uniprog.targets.connectors import CONNECTORS
from uniprog.targets.model import Preset

PROFILES, _ = loader.load_builtin()


def make_window(qtbot, settings: Settings | None = None, path: Path | None = None) -> MainWindow:  # type: ignore[no-untyped-def]
    window = MainWindow(PROFILES, settings or Settings(), settings_path=path, simulated=True)
    qtbot.addWidget(window)
    window.resize(1100, 700)
    return window


def test_empty_selection_shows_hint(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = make_window(qtbot)
    page = window.connection_page
    assert not page.empty_label.isHidden()
    assert page.table.isHidden()


@pytest.mark.parametrize(
    ("profile_id", "connector_id"),
    [(p.id, c) for p in PROFILES for c in p.connectors],
)
def test_every_profile_and_connector_renders(qtbot, profile_id: str, connector_id: str) -> None:  # type: ignore[no-untyped-def]
    window = make_window(qtbot)
    window.show()
    assert window.target_panel.select(profile_id, connector_id=connector_id)
    page = window.connection_page
    assert page.empty_label.isHidden()
    connector = CONNECTORS[connector_id]
    assert page.table.rowCount() == len(connector.nets)
    assert connector.cable in page.cable_label.text()
    for view in (page.header_view, page.footprint_view):
        assert not view.grab().isNull()
        assert set(view._hit) == set(connector.nets)  # every pin drawn


def test_pin3_warning_only_for_tc2030(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = make_window(qtbot)
    window.target_panel.select("stm32-swd", connector_id="tc2030")
    assert "pin 3" in window.connection_page.warnings_label.text()
    assert not window.connection_page.warnings_label.isHidden()
    window.target_panel.select("stm32-swd", connector_id="tc2050")
    assert window.connection_page.warnings_label.isHidden()


def test_profile_labels_appear_in_table(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = make_window(qtbot)
    window.target_panel.select("gowin-gw1n", connector_id="tc2050")
    table = window.connection_page.table
    names = {table.item(r, 0).text(): table.item(r, 1).text() for r in range(table.rowCount())}
    assert names["10"] == "RECONFIG_N" and names["7"] == "JTAGSEL_N" and names["4"] == "TCK"


def test_hover_finds_pin(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = make_window(qtbot)
    window.show()
    window.target_panel.select("i2c-24cxx", connector_id="soic8")
    view = window.connection_page.footprint_view
    view.grab()
    rect = view._hit[8]
    assert view.pin_at(rect.center()) == 8
    assert view.pin_at(QPointF(-10, -10)) is None


def test_family_and_connector_follow_profile(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = make_window(qtbot)
    panel = window.target_panel
    panel.select("i2c-24cxx", family_id="24c256")
    assert panel.family_id() == "24c256" and panel.connector_id() == "soic8"
    panel.select("fpga-jtag")
    assert panel.family_id() == "" and not panel.family_combo.isEnabled()
    assert panel.connector_id() == "tc2030"


def test_preset_save_open_and_modified_marker(qtbot, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    window = make_window(qtbot)
    window.target_panel.select("stm32-swd", family_id="g4", connector_id="tc2050")
    window.preset = Preset(name="Płytka A")
    path = tmp_path / "board" / "a.uniprog.toml"
    assert window.save_preset(path)
    assert "*" not in window.windowTitle()
    saved = presets.load(path)
    assert (saved.profile, saved.family, saved.connector, saved.engine) == (
        "stm32-swd",
        "g4",
        "tc2050",
        "openocd",
    )

    window.target_panel.select("spi-nor", connector_id="tc2030")
    assert window.preset_modified and "*" in window.windowTitle()

    assert window.open_preset(path)
    assert not window.preset_modified
    assert window.target_panel.profile().id == "stm32-swd"  # type: ignore[union-attr]
    assert window.target_panel.family_id() == "g4"
    assert window.target_panel.connector_id() == "tc2050"
    assert window.settings.recent_presets[0] == str(path)


def test_preset_with_unknown_profile_is_rejected(qtbot, tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
    path = tmp_path / "x.uniprog.toml"
    presets.save(Preset(name="X", profile="nope"), path)
    window = make_window(qtbot)
    assert not window.open_preset(path)
    assert window.preset is None


def test_window_state_is_restored(qtbot, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "settings.toml"
    first = make_window(qtbot, settings_store.load(path), path)
    first.target_panel.select("i2c-24cxx", family_id="24c64")
    first.store_state()
    second = make_window(qtbot, settings_store.load(path), path)
    assert second.target_panel.profile().id == "i2c-24cxx"  # type: ignore[union-attr]
    assert second.target_panel.family_id() == "24c64"


def test_switching_targets_leaves_no_stale_widgets(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = make_window(qtbot)
    panel = window.target_panel
    page = window.connection_page
    for profile_id in ("gowin-gw1n", "stm32-swd", "i2c-24cxx", "stm32-swd"):
        panel.select(profile_id)
        profile = panel.profile()
        assert profile is not None
        buttons = [b for b in panel.connector_group.buttons() if b.parent() is not None]
        assert len(buttons) == len(profile.connectors)
        shown = [n for n in profile.notes if page._applies(n, panel.connector_id())]
        assert len(page._checks) == max(1, len(shown))  # "brak" when there are no notes


def test_connector_specific_notes_are_filtered(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = make_window(qtbot)
    window.target_panel.select("stm32-swd", connector_id="tc2030")
    texts_shown = [c.text() for c in window.connection_page._checks]
    assert not any(t.startswith("TC2050:") for t in texts_shown)
    window.target_panel.select("stm32-swd", connector_id="tc2050")
    texts_shown = [c.text() for c in window.connection_page._checks]
    assert any(t.startswith("TC2050:") for t in texts_shown)
