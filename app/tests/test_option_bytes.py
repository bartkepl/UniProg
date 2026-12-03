"""STM32 option bytes: parsing, field maps, write commands, dialog (WF-23, ADR 0019)."""

import pytest

from test_gui_operations import run, set_vref
from uniprog.core import operations
from uniprog.core.events import DeviceState
from uniprog.errors import ProfileError
from uniprog.gui.main_window import MainWindow
from uniprog.hw.sim import SimProvider
from uniprog.storage.settings import Settings
from uniprog.targets import loader
from uniprog.tools import stm32_options
from uniprog.tools.fakes.openocd import option_session
from uniprog.tools.stm32_options import OptionState

PROFILES, _ = loader.load_builtin()


@pytest.fixture
def window(qtbot):  # type: ignore[no-untyped-def]
    provider = SimProvider()
    win = MainWindow(PROFILES, Settings(), simulated=True, provider=provider)
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    yield win, provider
    win.shutdown()


F1_READ = [
    "option byte register = 0x3fffffc",
    "write protection register = 0xffffffff",
    "read protection: off",
    "watchdog: software",
    "stop mode: no reset generated upon entry",
    "standby mode: reset generated upon entry",
    "user data = 0x1234",
]


# --- parsing --------------------------------------------------------------------------


def test_parse_f1() -> None:
    state = stm32_options.parse("stm32f1x", F1_READ)
    assert state is not None
    assert state.value == 0x1234_0003  # WDG_SW, nRST_STOP; reset on standby
    assert "poziom 0" in state.rdp
    fields = stm32_options.fields_for("stm32f1x", "f1")
    assert {f.name: f.get(state.value) for f in fields} == {
        "WDG_SW": 1,
        "nRST_STOP": 1,
        "nRST_STDBY": 0,
        "DATA": 0x1234,
    }


def test_parse_f2_f7_l4_h7() -> None:
    f4 = stm32_options.parse("stm32f2x", ["stm32f2x user_options 0x0EC"])
    assert f4 is not None and f4.value == 0xEC and f4.boot_addr is None
    f7 = stm32_options.parse(
        "stm32f2x", ["stm32f2x user_options 0x0FC, boot_add0 0x0080, boot_add1 0x0040"]
    )
    assert f7 is not None and f7.boot_addr == (0x80, 0x40)
    l4 = stm32_options.parse("stm32l4x", ["Option Register: <0x40022020> = 0xffeff8aa"], 0x20)
    assert l4 is not None and l4.value == 0xFFEFF8AA and l4.rdp == "poziom 0"
    h7 = stm32_options.parse("stm32h7x", ["Option Register: <0x5200201c> = 0x1fe6aaf0"], 0x1C)
    assert h7 is not None and h7.rdp == "poziom 0"
    assert stm32_options.parse("stm32l4x", ["nothing"]) is None


def test_field_maps() -> None:
    assert stm32_options.fields_for("stm32l4x", "l4") == stm32_options.L4_FIELDS
    assert stm32_options.fields_for("stm32l4x", "g0") == ()  # register value only
    g4 = {f.name: f for f in stm32_options.fields_for("stm32l4x", "g4")}
    assert g4["DBANK"].mask == 1 << 22 and g4["NRST_MODE"].mask == 0x30000000
    assert "nBOOT0" not in {f.name for f in stm32_options.L4_FIELDS}
    bor = stm32_options.L4_FIELDS[0]
    assert (bor.shift, bor.width) == (8, 3)
    assert bor.put(0xFFEFF8AA, 4) == 0xFFEFFCAA


# --- write rules ----------------------------------------------------------------------


def test_rdp_is_never_written() -> None:
    l4 = OptionState("stm32l4x", 0xFFEFF8AA, 0x20)
    assert "RDP" in stm32_options.refusal(l4, 0xFFEFF8CC)  # level 2
    assert "RDP" in stm32_options.refusal(l4, 0xFFEFF800)
    assert "Brak zmian" in stm32_options.refusal(l4, l4.value)
    assert stm32_options.refusal(l4, 0xFFEEF8AA) == ""  # IWDG_SW
    h7 = OptionState("stm32h7x", 0x1FE6AAF0, 0x1C)
    assert "RDP" in stm32_options.refusal(h7, 0x1FE6CCF0)
    f4 = OptionState("stm32f2x", 0xEC)
    assert "RDP" in stm32_options.refusal(f4, 0xED)  # bit 0 is not a user option


def test_write_commands() -> None:
    f1 = OptionState("stm32f1x", 0x1234_0003)
    tcl = stm32_options.write_commands(f1, 0x00FF_0002)
    assert "stm32f1x options_write 0 HWWDG NORSTSTOP RSTSTNDBY USEROPT 0x00ff" in tcl
    assert tcl.index("options_write") < tcl.index("reset halt; stm32f1x options_read")
    f7 = OptionState("stm32f2x", 0xFC, boot_addr=(0x80, 0x40))
    assert "options_write 0 0x0dc 0x0080 0x0040" in stm32_options.write_commands(f7, 0xDC)
    l4 = OptionState("stm32l4x", 0xFFEFF8AA, 0x20)
    tcl = stm32_options.write_commands(l4, 0xFFEEF8AA)
    assert "stm32l4x option_write 0 0x20 0xffeef8aa 0x00010000" in tcl
    h7 = OptionState("stm32h7x", 0x1FE6AAF0, 0x1C)
    tcl = stm32_options.write_commands(h7, 0x1FE6AAF4)
    assert "option_write 0 0x20 0x1fe6aaf4 0x00000004" in tcl
    assert "option_read 0 0x1c" in tcl


def test_changes_and_verify() -> None:
    l4 = OptionState("stm32l4x", 0xFFEFF8AA, 0x20)
    changed = stm32_options.changes(l4, 0xFFEEF8AA, stm32_options.L4_FIELDS)
    assert [(c.name, c.old, c.new) for c in changed] == [("IWDG_SW", 1, 0)]
    raw = stm32_options.changes(l4, 0xFFEEF8AA, ())
    assert raw[0].name == "bity 0x00010000"
    after = OptionState("stm32l4x", 0xFFEEF8AA, 0x20)
    assert stm32_options.verify(l4, 0xFFEEF8AA, after) == ""
    assert "różni" in stm32_options.verify(l4, 0xFFEEF8AA, l4)
    assert "Brak odczytu" in stm32_options.verify(l4, 0xFFEEF8AA, None)


def test_fake_openocd_session_round_trip() -> None:
    f1 = OptionState("stm32f1x", 0x00FF_0007)
    lines = option_session(stm32_options.write_commands(f1, 0x0042_0001))
    after = stm32_options.parse("stm32f1x", lines)
    assert after is not None and after.value == 0x0042_0001


def test_write_requires_a_read() -> None:
    profile = next(p for p in PROFILES if p.id == "stm32-swd")
    request = operations.OperationRequest(
        profile, profile.family("l4"), "tc2050", "openocd", "option-bytes-write"
    )
    with pytest.raises(ProfileError):
        operations.build_job(request, lambda name: None)


# --- GUI ------------------------------------------------------------------------------------


def test_read_edit_write_verify(qtbot, window, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    win.target_panel.select("stm32-swd", family_id="l4", connector_id="tc2050")
    set_vref(qtbot, win, True)
    run(qtbot, win, "option-bytes")
    dialog = win.options_dialog
    assert dialog is not None and dialog.state.value == 0xFFEFF8AA
    names = [f.name for f in dialog.fields]
    dialog.editors[names.index("IWDG_SW")].setValue(0)
    assert dialog.value() == 0xFFEEF8AA
    asked: list[str] = []
    monkeypatch.setattr(dialog, "confirm", lambda text: asked.append(text) or True)
    assert dialog.write()
    assert "IWDG_SW: 0x1 → 0x0" in asked[0]
    qtbot.waitUntil(lambda: not win.busy, timeout=15000)
    assert "zakończono pomyślnie" in win.statusBar().currentMessage()
    assert win.options_dialog is dialog and dialog.state.value == 0xFFEEF8AA
    dialog.close()


def test_write_verification_failure(qtbot, window, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    win.target_panel.select("stm32-swd", family_id="g0", connector_id="tc2050")
    set_vref(qtbot, win, True)
    run(qtbot, win, "option-bytes")
    dialog = win.options_dialog
    assert dialog is not None and not dialog.fields  # register value only
    dialog.raw.setText("0xFFEEF8AA")
    monkeypatch.setattr(dialog, "confirm", lambda text: True)
    monkeypatch.setenv("UNIPROG_FAKE_SCENARIO", "verify-fail")
    assert dialog.write()
    qtbot.waitUntil(lambda: not win.busy, timeout=15000)
    assert "różni" in win.log_page.visible_text()
    assert dialog.state.value == 0xFFEFF8AA  # unchanged after a failed write
    dialog.close()
