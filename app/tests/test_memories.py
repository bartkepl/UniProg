"""Built-in memory drivers on the simulator models (doc/app/pamieci.md, WF-40, WF-50 - WF-52)."""

import random
from pathlib import Path

import pytest

from uniprog.core import modes
from uniprog.errors import InterlockError, NackError, UniprogError, VerifyError
from uniprog.hw import pins
from uniprog.hw.sim import SimBoard, SimI2cBus, SimSpiBus
from uniprog.hw.sim_memories import Sim24Cxx, SimSpiNor, build_sfdp
from uniprog.memories import compare, hexfile, sfdp
from uniprog.memories.i2c_eeprom import EepromType, I2cEeprom, scan
from uniprog.memories.spi_nor import SpiNor
from uniprog.targets import loader

I2C_FAMILIES = {
    f.id: f for f in next(p for p in loader.load_builtin()[0] if p.id == "i2c-24cxx").families
}


def i2c_board(*devices: Sim24Cxx) -> tuple[SimBoard, SimI2cBus]:
    board = SimBoard()
    board.i2c_devices.extend(devices)
    board.lines.value = pins.I2C_ACTIVE | pins.I2C_PWR_EN
    return board, SimI2cBus(board)


def spi_board(device: SimSpiNor) -> tuple[SimBoard, SimSpiBus]:
    board = SimBoard()
    board.spi_device = device
    board.set_input(pins.VREF_OK, True)
    board.lines.value = pins.DEFAULT
    return board, SimSpiBus(board)


# --- helpers ------------------------------------------------------------------------


def test_differences() -> None:
    ranges = compare.differences(b"\x00\x01\x02\x03", b"\x00\xff\xff\x03\x04", base=0x100)
    assert ranges == [compare.Difference(0x101, 0x103), compare.Difference(0x104, 0x105)]
    assert compare.count_bytes(ranges) == 3
    assert compare.differences(b"abc", b"abc") == []


def test_hex_round_trip(tmp_path: Path) -> None:
    data = bytes(random.Random(1).randrange(256) for _ in range(0x300))
    path = tmp_path / "x.hex"
    hexfile.save(path, data, base=0x0800FF00)  # crosses a 64 KiB boundary
    image = hexfile.load(path)
    assert image.base == 0x0800FF00 and image.data == data
    bin_path = tmp_path / "x.bin"
    hexfile.save(bin_path, data)
    assert hexfile.load(bin_path).data == data


def test_hex_errors() -> None:
    with pytest.raises(UniprogError):
        hexfile.parse_hex(":0100000000FE\n")  # bad checksum
    with pytest.raises(UniprogError):
        hexfile.parse_hex("garbage\n")
    assert hexfile.parse_hex(":0400000001020304F2\n:00000001FF\n").data == b"\x01\x02\x03\x04"


def test_sfdp_parse() -> None:
    info = sfdp.parse(build_sfdp(1 << 22, [(4096, 0x20), (32768, 0x52), (65536, 0xD8)]))
    assert info is not None and info.size == 1 << 22
    assert info.erase_types == [(4096, 0x20), (32768, 0x52), (65536, 0xD8)]
    big = sfdp.parse(build_sfdp(1 << 26, [(4096, 0x20)], addr4=True))
    assert big is not None and big.size == 1 << 26 and big.addr4_supported
    assert sfdp.parse(b"\xff" * 64) is None


# --- I2C EEPROM -----------------------------------------------------------------------


@pytest.mark.parametrize("family_id", list(I2C_FAMILIES))
def test_eeprom_write_read_all_types(family_id: str) -> None:
    kind = EepromType.from_params(I2C_FAMILIES[family_id].params)
    model = Sim24Cxx(kind.size, kind.page, kind.addr_bytes, kind.block_bits, write_cycle_s=0)
    _, bus = i2c_board(model)
    eeprom = I2cEeprom(bus, kind)
    data = bytes(random.Random(kind.size).randrange(256) for _ in range(kind.size))
    eeprom.write(0, data)
    assert bytes(model.data) == data
    assert eeprom.read() == data
    eeprom.verify(0, data)


def test_eeprom_partial_write_respects_pages() -> None:
    model = Sim24Cxx(256, 8, 1, 0, write_cycle_s=0)
    _, bus = i2c_board(model)
    eeprom = I2cEeprom(bus, EepromType(256, 8, 1, 0))
    eeprom.write(5, b"ABCDEFGHIJ")  # crosses the page at 8
    assert bytes(model.data[5:15]) == b"ABCDEFGHIJ"
    assert model.data[0:5] == b"\xff" * 5


def test_eeprom_waits_for_write_cycle() -> None:
    model = Sim24Cxx(256, 8, 1, 0, write_cycle_s=0.003)
    _, bus = i2c_board(model)
    I2cEeprom(bus, EepromType(256, 8, 1, 0)).write(0, bytes(range(32)))
    assert bytes(model.data[:32]) == bytes(range(32))


def test_eeprom_stuck_busy_times_out(monkeypatch: pytest.MonkeyPatch) -> None:
    model = Sim24Cxx(256, 8, 1, 0, write_cycle_s=1.0)
    _, bus = i2c_board(model)
    with pytest.raises(NackError):
        I2cEeprom(bus, EepromType(256, 8, 1, 0)).write(0, bytes(16))


def test_eeprom_wp_high_needs_forced_low() -> None:
    model = Sim24Cxx(256, 8, 1, 0, write_cycle_s=0, wp_high=True)
    board, bus = i2c_board(model)
    eeprom = I2cEeprom(bus, EepromType(256, 8, 1, 0))
    eeprom.write(0, b"\x00" * 8)
    with pytest.raises(VerifyError):
        eeprom.verify(0, b"\x00" * 8)
    control = board.open_gpio().control
    with modes.write_protect_forced_low(control):
        eeprom.write(0, b"\x00" * 8)
    eeprom.verify(0, b"\x00" * 8)
    assert not board.lines.value & pins.I2C_WP_LO  # BL-7


def test_eeprom_bit_flip_reported_with_address() -> None:
    model = Sim24Cxx(256, 8, 1, 0, write_cycle_s=0)
    model.flip_bit_at = 0x42
    _, bus = i2c_board(model)
    with pytest.raises(VerifyError) as exc:
        I2cEeprom(bus, EepromType(256, 8, 1, 0)).verify(0, b"\xff" * 256)
    assert exc.value.address == 0x42


def test_scan_finds_block_addresses() -> None:
    _, bus = i2c_board(Sim24Cxx(2048, 16, 1, 3))
    assert scan(bus) == list(range(0x50, 0x58))


def test_bus_dead_without_routing() -> None:
    board, bus = i2c_board(Sim24Cxx(256, 8, 1, 0))
    board.lines.value = pins.DEFAULT
    assert scan(bus) == []


# --- mode transitions -----------------------------------------------------------------


def test_enter_i2c_order_and_power() -> None:
    board = SimBoard()
    control = board.open_gpio().control
    board.lines.history.clear()
    powered = modes.enter_i2c(control, allow_power=True, sleep=lambda _: None)
    assert powered
    masks = [mask for _, mask in board.lines.history]
    assert masks[0] == pins.MODE_SWD | pins.LED_ACT  # mux first (sprzet.md 3)
    assert masks[1] == pins.J1P3_DIR | pins.DIO_DIR
    assert masks[-1] == pins.I2C_EN  # buffer last
    modes.exit_i2c(control)
    assert board.lines.value & pins.CONTROL_OUT == pins.DEFAULT


def test_enter_i2c_target_powered_does_not_supply() -> None:
    board = SimBoard()
    board.set_input(pins.I2C_VCC_OK, True)
    control = board.open_gpio().control
    assert not modes.enter_i2c(control, allow_power=True, sleep=lambda _: None)
    assert not board.lines.value & pins.I2C_PWR_EN  # BL-3


def test_enter_i2c_short_circuit() -> None:
    board = SimBoard()
    board.i2c_short = True
    control = board.open_gpio().control
    with pytest.raises(InterlockError) as exc:
        modes.enter_i2c(control, allow_power=True, sleep=lambda _: None)
    assert exc.value.details == "BL-4"
    assert not board.lines.value & pins.I2C_PWR_EN


def test_enter_i2c_without_supply_permission() -> None:
    board = SimBoard()
    control = board.open_gpio().control
    with pytest.raises(InterlockError) as exc:
        modes.enter_i2c(control, allow_power=False, sleep=lambda _: None)
    assert exc.value.details == "BL-5"


# --- SPI NOR --------------------------------------------------------------------------


def test_spi_identify_sfdp_and_jedec() -> None:
    _, bus = spi_board(SimSpiNor())
    info = SpiNor(bus).identify()
    assert info.size == 1 << 20 and info.from_sfdp and info.manufacturer == "Winbond"
    _, bus = spi_board(SimSpiNor(jedec=b"\xc8\x40\x16", size=1 << 22, sfdp=False))
    info = SpiNor(bus).identify()
    assert info.size == 1 << 22 and not info.from_sfdp


def test_spi_no_answer() -> None:
    board, bus = spi_board(SimSpiNor())
    board.set_input(pins.VREF_OK, False)
    with pytest.raises(UniprogError, match="Brak odpowiedzi"):
        SpiNor(bus).identify()


def test_spi_program_verify_unaligned() -> None:
    model = SimSpiNor(busy_s=0)
    model.data[0x1000:0x2000] = b"\x00" * 0x1000  # dirty data to be erased
    _, bus = spi_board(model)
    flash = SpiNor(bus)
    data = bytes(random.Random(7).randrange(256) for _ in range(5000))
    flash.erase_range(0x1100, len(data))
    flash.program(0x1100, data)
    flash.verify(0x1100, data)
    assert model.data[0x1000:0x1100] == b"\xff" * 0x100  # whole sector erased


def test_spi_protection() -> None:
    model = SimSpiNor(protected=True, busy_s=0)
    _, bus = spi_board(model)
    flash = SpiNor(bus)
    flash.program(0, b"\x00" * 16)
    assert model.data[:16] == b"\xff" * 16  # ignored while protected
    assert flash.unprotect()
    assert not flash.unprotect()
    flash.program(0, b"\x00" * 16)
    assert model.data[:16] == b"\x00" * 16


def test_spi_4byte_addressing() -> None:
    model = SimSpiNor(jedec=b"\xef\x40\x19", size=1 << 25, busy_s=0)
    _, bus = spi_board(model)
    flash = SpiNor(bus)
    assert flash.identify().addr4
    flash.erase_range(0x1FFF000, 16)
    flash.program(0x1FFF000, b"ABCD")
    assert flash.read(0x1FFF000, 4) == b"ABCD"
    assert model.data[0x1FFF000:0x1FFF004] == b"ABCD"


def test_spi_chip_erase() -> None:
    model = SimSpiNor(busy_s=0)
    model.data[:4] = b"\x00\x00\x00\x00"
    _, bus = spi_board(model)
    SpiNor(bus).erase_chip()
    assert model.data[:4] == b"\xff" * 4
