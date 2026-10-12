"""hw/pins.py against doc/uniprog.md chapter 13 and doc/app/sprzet.md chapters 1-2."""

from uniprog.hw import pins

from docs import APP_DOC, SPEC, strip_code, table_after


def test_gpio_map_matches_spec_chapter_13() -> None:
    rows = table_after(SPEC, "## 13. Mapa GPIO i stany domyślne")
    spec = {}
    for pin, bit, net, *_ in rows:
        if strip_code(net) == "MPSSE":
            continue
        spec[strip_code(net)] = (pin, int(bit, 16))
    for line in pins.LINES:
        if line.direction is pins.Direction.MPSSE:
            continue
        assert spec[line.net] == (line.pin, line.mask), line.net
    assert len(spec) == 12


def test_resistors_match_spec_chapter_13() -> None:
    rows = table_after(SPEC, "## 13. Mapa GPIO i stany domyślne")
    for _pin, _bit, net, resistor, _state in rows:
        line = pins.BY_NET.get(strip_code(net))
        if line is None or not line.resistor:
            continue
        assert resistor.startswith(line.resistor), line.net
        if line.pull is pins.Pull.UP:
            assert "pull-up" in resistor
        if line.pull is pins.Pull.DOWN:
            assert "pull-down" in resistor


def test_bit_table_matches_sprzet() -> None:
    rows = table_after(APP_DOC / "sprzet.md", "## 1. Mapa bitów (`hw/pins.py`)")
    assert len(rows) == 16
    for bit, mask, name, *_ in rows:
        line = pins.LINES[int(bit)]
        assert line.net == strip_code(name)
        assert line.mask == int(mask, 16)


def test_control_out_mask() -> None:
    assert pins.CONTROL_OUT == 0xCDF0
    assert pins.CONTROL_OUT_AUX == 0xCFF0


def test_mode_states_match_sprzet() -> None:
    rows = table_after(APP_DOC / "sprzet.md", "## 2. Stany trybów")
    states = {strip_code(name): value for name, value, _ in rows}
    assert int(states["DEFAULT"], 16) == pins.DEFAULT
    assert int(states["SPI_HOST_RESET"], 16) == pins.SPI_HOST_RESET
    assert int(states["I2C_IDLE"], 16) == pins.I2C_IDLE
    assert int(states["I2C_ACTIVE"], 16) == pins.I2C_ACTIVE
    assert int(states["+ I2C_PWR_EN"].lstrip("+"), 16) == pins.I2C_PWR_EN
    assert int(states["+ I2C_WP_LO"].lstrip("+"), 16) == pins.I2C_WP_LO
    assert strip_code(states["SWD (OpenOCD)"]) == f"layout_init 0x{pins.OPENOCD_INIT_SWD:04x}"
    assert strip_code(states["JTAG (OpenOCD)"]) == f"layout_init 0x{pins.OPENOCD_INIT_JTAG:04x}"


def test_default_equals_resistor_state() -> None:
    """DEFAULT must equal the state the board has without software (chapter 13)."""
    assert pins.resistor_default() == pins.DEFAULT


def test_openocd_values_in_spec_chapter_17() -> None:
    text = SPEC.read_text(encoding="utf-8")
    assert f"ftdi layout_init  0x{pins.OPENOCD_INIT_SWD:04x}  0x{pins.OPENOCD_DIR:04x}" in text
    assert f"ftdi layout_init  0x{pins.OPENOCD_INIT_JTAG:04x}  0x{pins.OPENOCD_DIR:04x}" in text
    assert f"nSRST    -oe   0x{pins.OPENOCD_NSRST_SWD:04x}" in text
    assert f"nSRST -oe 0x{pins.OPENOCD_NSRST_JTAG:04x}" in text
    assert f"ftdi vid_pid 0x{pins.UNIPROG_VID:04x} 0x{pins.UNIPROG_PID:04x}" in text


def test_describe_round_trip() -> None:
    levels = pins.describe(pins.I2C_ACTIVE)
    assert levels["I2C_EN"] == 1 and levels["MODE_SWD"] == 1 and levels["J1P3_DIR"] == 0
