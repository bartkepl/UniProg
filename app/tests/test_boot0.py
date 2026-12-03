"""BOOT0 through AUX on TC2050 pin 7 (WF-22)."""

import pytest

from test_gui_operations import run, set_vref
from uniprog.core import operations
from uniprog.core.events import DeviceState
from uniprog.errors import ProfileError
from uniprog.gui.main_window import MainWindow
from uniprog.hw import pins
from uniprog.hw.sim import SimProvider
from uniprog.storage.settings import Settings
from uniprog.targets import loader
from uniprog.targets.connectors import Interface
from uniprog.tools import openocd

PROFILES, _ = loader.load_builtin()
STM32 = next(p for p in PROFILES if p.id == "stm32-swd")


@pytest.fixture
def window(qtbot):  # type: ignore[no-untyped-def]
    provider = SimProvider()
    win = MainWindow(PROFILES, Settings(), simulated=True, provider=provider)
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: win.device_state is DeviceState.IDLE, timeout=5000)
    yield win, provider
    win.shutdown()


def test_adapter_config_holds_boot0_from_init() -> None:
    plain = openocd.adapter_config(Interface.SWD, "UP000001")
    assert "AUX" not in plain and "layout_init 0x0110 0xcdfb" in plain
    low = openocd.adapter_config(Interface.SWD, "UP000001", boot0=0)
    assert "layout_init 0x0510 0xcffb" in low
    assert "layout_signal AUX -data 0x0200 -oe 0x0400" in low
    high = openocd.adapter_config(Interface.SWD, "UP000001", boot0=1)
    assert "layout_init 0x0710 0xcffb" in high
    assert pins.AUX_DIR | pins.AUX_DATA == 0x0600


def test_profile_and_connector_checks() -> None:
    assert STM32.aux == "boot0"
    request = operations.OperationRequest(
        STM32, STM32.family("l4"), "tc2030", "openocd", "identify", boot0=1
    )
    with pytest.raises(ProfileError, match="TC2050"):
        operations.build_job(request, lambda name: None)
    other = next(p for p in PROFILES if p.id == "cortex-m-swd")
    assert other.aux == ""
    with pytest.raises(ProfileError):
        loader.parse_profile({**_minimal(), "aux": "wp"}, "test")


def _minimal() -> dict[str, object]:
    return {
        "schema": 1,
        "id": "x",
        "name": "X",
        "category": "ARM",
        "interface": "swd",
        "connectors": ["tc2050"],
        "engines": ["openocd"],
        "operations": ["identify"],
    }


def test_operations_page_option(qtbot, window, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    win, _ = window
    configs: list[str] = []
    original = openocd.adapter_config

    def capture(*args, **kwargs):  # type: ignore[no-untyped-def]
        text = original(*args, **kwargs)
        configs.append(text)
        return text

    monkeypatch.setattr(openocd, "adapter_config", capture)
    page = win.operations_page
    win.target_panel.select("stm32-swd", family_id="l4", connector_id="tc2030")
    assert not page.boot0.isVisibleTo(page)
    win.target_panel.select("stm32-swd", family_id="l4", connector_id="tc2050")
    assert page.boot0.isVisibleTo(page)
    page.boot0.setCurrentIndex(page.boot0.findData(1))
    assert page.values()["boot0"] == 1
    set_vref(qtbot, win, True)
    run(qtbot, win, "identify", boot0=1)
    assert "layout_init 0x0710" in configs[-1]
    page.apply_values({"boot0": ""})
    assert page.boot0_value() is None
