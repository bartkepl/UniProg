"""Target profiles: built-in set and validation (WF-10, WF-11, dane.md 2.3)."""

from pathlib import Path

import pytest

from uniprog.errors import ProfileError
from uniprog.targets import loader
from uniprog.targets.connectors import CONNECTORS, Interface

EXPECTED = {
    "stm32-swd",
    "cortex-m-swd",
    "jtag-device",
    "fpga-jtag",
    "gowin-gw1n",
    "ice40-spi",
    "spi-nor",
    "i2c-24cxx",
    "stm32-uart",
    "esp-rom",
    "avr-updi",
    "msp430-bsl",
}

MINIMAL = """
schema = 1
id = "x"
name = "X"
category = "ARM"
interface = "swd"
connectors = ["tc2030"]
engines = ["openocd"]
operations = ["identify"]
"""


def test_builtin_profiles_load_without_errors() -> None:
    profiles, errors = loader.load_builtin()
    assert errors == []
    assert {p.id for p in profiles} == EXPECTED


def test_builtin_profiles_are_consistent() -> None:
    profiles, _ = loader.load_builtin()
    for profile in profiles:
        for connector_id in profile.connectors:
            for pin in profile.labels_for(connector_id):
                assert pin in CONNECTORS[connector_id].nets
        if profile.interface is Interface.SWD and "tc2030" in profile.connectors:
            assert profile.warnings, "pin 3 warning required (WF-14)"


def test_stm32_families_have_openocd_fields() -> None:
    profiles, _ = loader.load_builtin()
    stm32 = next(p for p in profiles if p.id == "stm32-swd")
    assert "rdp-unlock" in stm32.operations  # WF-23
    for family in stm32.families:
        assert family.params["target_cfg"].startswith("target/stm32")
        assert family.params["flash_driver"].startswith("stm32")
        assert family.params["flash_base"] == 0x08000000


def test_i2c_families_geometry() -> None:
    profiles, _ = loader.load_builtin()
    i2c = next(p for p in profiles if p.id == "i2c-24cxx")
    for family in i2c.families:
        size, page = family.params["size"], family.params["page"]
        assert size % page == 0
        addressable = 256 ** family.params["addr_bytes"] * 2 ** family.params["block_bits"]
        assert size <= addressable
        if family.params["addr_bytes"] == 1 and family.id != "24c01":
            assert addressable == size  # block bits extend the 8-bit word address


def test_minimal_profile() -> None:
    profile = loader.load_profile_text(MINIMAL, "t")
    assert profile.interface is Interface.SWD and profile.families == ()


@pytest.mark.parametrize(
    ("replace", "message"),
    [
        ('interface = "swd"', 'interface = "uart"'),
        ('connectors = ["tc2030"]', 'connectors = ["soic8"]'),
        ('connectors = ["tc2030"]', 'connectors = ["j9"]'),
        ('engines = ["openocd"]', 'engines = ["i2c-builtin"]'),
        ('operations = ["identify"]', 'operations = ["fly"]'),
        ("schema = 1", "schema = 9"),
        ('name = "X"', 'name = "X"\ncolour = "red"'),
    ],
)
def test_invalid_profiles_rejected(replace: str, message: str) -> None:
    with pytest.raises(ProfileError):
        loader.load_profile_text(MINIMAL.replace(replace, message), "t")


def test_label_on_foreign_connector_rejected() -> None:
    text = MINIMAL + 'labels = { "tc2050.7" = "BOOT0" }\n'
    with pytest.raises(ProfileError):
        loader.load_profile_text(text, "t")


def test_label_on_missing_pin_rejected() -> None:
    text = MINIMAL + 'labels = { "tc2030.9" = "X" }\n'
    with pytest.raises(ProfileError):
        loader.load_profile_text(text, "t")


def test_duplicate_family_rejected() -> None:
    text = MINIMAL + '[[family]]\nid = "a"\nname = "A"\n[[family]]\nid = "a"\nname = "B"\n'
    with pytest.raises(ProfileError):
        loader.load_profile_text(text, "t")


def test_bad_profile_is_skipped_not_fatal() -> None:
    profiles, errors = loader.load_profiles([("a", MINIMAL), ("b", "x ="), ("c", MINIMAL)])
    assert [p.id for p in profiles] == ["x"]
    assert len(errors) == 2  # syntax error and duplicate id


def test_user_profile_replaces_builtin(tmp_path: Path) -> None:
    user = MINIMAL.replace('id = "x"', 'id = "stm32-swd"').replace('"X"', '"Mój STM32"')
    (tmp_path / "stm32.toml").write_text(user, encoding="utf-8")
    profiles, errors = loader.load_all(tmp_path)
    assert errors == []
    stm32 = [p for p in profiles if p.id == "stm32-swd"]
    assert len(stm32) == 1 and stm32[0].name == "Mój STM32"
