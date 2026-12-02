"""FT232H EEPROM image and diagnostic report (WF-04, WF-05, TS-02)."""

from types import SimpleNamespace

from pyftdi.ftdi import Ftdi

from uniprog.core import diagnostics
from uniprog.hw import ft_eeprom, pins
from uniprog.hw.board import DeviceInfo


def by_field(checks: list[ft_eeprom.Check]) -> dict[str, ft_eeprom.Check]:
    return {c.field: c for c in checks}


def patched(data: bytes, offset: int, value: int) -> bytes:
    image = bytearray(data)
    image[offset] = value
    body = bytes(image[: ft_eeprom.SIZE - 2])
    image[ft_eeprom.SIZE - 2 :] = ft_eeprom.checksum(body).to_bytes(2, "little")
    return bytes(image)


def test_template_image_matches_the_specification() -> None:
    config = ft_eeprom.decode(ft_eeprom.build_image("UP000001"))
    assert (config.vid, config.pid) == (pins.UNIPROG_VID, pins.UNIPROG_PID)
    assert (config.manufacturer, config.product, config.serial) == (
        "Uniprog",
        "Uniprog",
        "UP000001",
    )
    assert config.serial_enabled and config.checksum_ok
    assert config.port_type == 0 and not config.vcp_driver
    assert config.max_power_ma == 500 and not config.self_powered
    checks = ft_eeprom.compare(config)
    assert all(c.ok for c in checks)
    assert ft_eeprom.all_ok(checks)


def test_template_equals_the_ft_prog_image() -> None:
    # EEPROM written by FT_PROG on board UP000001 (rev. A bring-up, U2), only non-zero bytes
    image = ft_eeprom.build_image("UP000001")
    expected_head = bytes.fromhex("0000091201000009 80FA080000 00A010 B010C012".replace(" ", ""))
    assert image[:0x14] == expected_head
    assert image[0x1E] == 0x56
    assert (image[0x5C], image[0x5D], image[0x8A]) == (0x02, 0x03, 0x48)
    assert image[0xFE:] == bytes.fromhex("BC45")


def test_missing_ft_prog_bytes_are_critical() -> None:
    image = patched(ft_eeprom.build_image("UP000001"), 0x8A, 0x00)
    checks = ft_eeprom.compare(ft_eeprom.decode(image))
    assert not by_field(checks)["Bajty nieopisane (0x5C, 0x5D, 0x8A)"].ok
    assert not ft_eeprom.all_ok(checks)


def test_checksum_agrees_with_pyftdi() -> None:
    body = ft_eeprom.build_image("UP000042")[: ft_eeprom.SIZE - 2]
    stub = SimpleNamespace(device_version=0x0900)
    assert ft_eeprom.checksum(body) == Ftdi.calc_eeprom_checksum(stub, body)  # type: ignore[arg-type]


def test_blank_eeprom() -> None:
    config = ft_eeprom.decode(b"\xff" * ft_eeprom.SIZE)
    assert config.blank
    checks = ft_eeprom.compare(config)
    assert len(checks) == 1 and not checks[0].ok


def test_vcp_driver_and_cbus_function_are_reported() -> None:
    image = ft_eeprom.build_image("UP000001")
    image = patched(image, 0x00, 0x10)  # Virtual COM Port
    image = patched(image, 0x19, 0x01)  # C2 = TXLED#
    checks = by_field(ft_eeprom.compare(ft_eeprom.decode(image)))
    assert not checks["Port A Driver"].ok
    assert checks["Port A Driver"].actual == "Virtual COM Port"
    assert not checks["C2"].ok and checks["C2"].actual == "TXLED#"
    assert checks["C3"].ok
    assert not ft_eeprom.all_ok(list(checks.values()))


def test_factory_identity_and_wrong_strings() -> None:
    image = ft_eeprom.build_image("XX12", manufacturer="FTDI")
    image = patched(image, 0x02, 0x03)
    image = patched(image, 0x03, 0x04)
    image = patched(image, 0x04, 0x14)
    image = patched(image, 0x05, 0x60)
    checks = by_field(ft_eeprom.compare(ft_eeprom.decode(image)))
    assert not checks["VID / PID"].ok and checks["VID / PID"].actual == "0403 / 6014"
    assert not checks["Serial Number"].ok
    manufacturer = checks["Manufacturer"]
    assert not manufacturer.ok and not manufacturer.critical


def test_checksum_mismatch_is_a_warning_only() -> None:
    image = bytearray(ft_eeprom.build_image("UP000001"))
    image[-1] ^= 0xFF
    checks = ft_eeprom.compare(ft_eeprom.decode(bytes(image)))
    assert ft_eeprom.all_ok(checks)
    assert not by_field(checks)["Suma kontrolna"].ok


def test_diagnostic_report_sections(tmp_path) -> None:  # type: ignore[no-untyped-def]
    log_file = tmp_path / "uniprog.log"
    log_file.write_text("line 1\nline 2\n", encoding="utf-8")
    text = diagnostics.build(
        diagnostics.DiagnosticData(
            state="BEZCZYNNE",
            serial="UP000001",
            devices=[DeviceInfo("UP000001", "Uniprog", True, True)],
            lines=pins.DEFAULT | pins.VREF_OK,
            eeprom=ft_eeprom.build_image("UP000001"),
            board_test="A1 OK",
            tools="OpenOCD: 0.12.0",
            log_file=log_file,
        )
    )
    for section in ("Wersje", "Urządzenia USB", "Linie sterujące", "EEPROM FT232H", "Test płytki"):
        assert f"== {section} ==" in text
    assert "1209:0001" in text and "OK  VID / PID" in text
    assert "VREF_OK     1" in text
    assert "line 2" in text
    assert "0000  00 00 09 12" in text  # hex dump of the image
