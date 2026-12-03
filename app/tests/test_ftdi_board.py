"""pyftdi board driver and USB enumeration on fake pyftdi controllers (sprzet.md 4, 7)."""

from typing import Any, ClassVar

import pytest

from uniprog.errors import DeviceError, NackError
from uniprog.hw import ftdi_board, pins
from uniprog.hw import usb as uusb


class FakeGpio:
    instances: ClassVar[list["FakeGpio"]] = []

    def __init__(self) -> None:
        self.configured: dict[str, Any] = {}
        self.writes: list[int] = []
        self.direction = 0
        self.pins = 0
        self.closed = False
        self.is_connected = True
        self.ftdi = self
        FakeGpio.instances.append(self)

    def configure(self, url: str, **kwargs: Any) -> None:
        self.configured = {"url": url, **kwargs}
        self.direction = kwargs["direction"]

    def write(self, value: int) -> None:
        self.writes.append(value)

    def read(self) -> tuple[int]:
        return (pins.DEFAULT | pins.VREF_OK,)

    def set_direction(self, mask: int, direction: int) -> None:
        self.direction = direction

    def read_eeprom(self, addr: int, length: int, size: int) -> bytes:
        return bytes(range(length))

    def overwrite_eeprom(self, data: bytes, dry_run: bool = True) -> None:
        self.eeprom_written = (bytes(data), dry_run)

    def close(self) -> None:
        self.closed = True
        self.is_connected = False


class FakeBus:
    instances: ClassVar[list["FakeBus"]] = []

    def __init__(self, **kwargs: Any) -> None:
        self.calls: list[tuple[str, Any]] = [("init", kwargs)]
        self.gpio_value = 0
        FakeBus.instances.append(self)

    def configure(self, url: str, **kwargs: Any) -> None:
        self.calls.append(("configure", kwargs))

    def set_gpio_direction(self, pins_: int, direction: int) -> None:
        self.calls.append(("set_gpio_direction", (pins_, direction)))

    def write_gpio(self, value: int) -> None:
        self.calls.append(("write_gpio", value))
        self.gpio_value = value

    def read_gpio(self, with_output: bool = False) -> int:
        return self.gpio_value | 0xFFFF0000

    def write(self, address: int, data: bytes) -> None:
        from pyftdi.i2c import I2cNackError

        raise I2cNackError("NACK")

    def exchange(self, address: int, data: bytes, length: int) -> bytes:
        return bytes(length)

    def poll(self, address: int) -> bool:
        return address == 0x50

    def get_port(self, cs: int, freq: float, mode: int) -> "FakeBus":
        self.calls.append(("get_port", (cs, freq, mode)))
        return self

    def close(self) -> None:
        self.calls.append(("close", None))


ENTRY = uusb.UsbEntry(pins.UNIPROG_VID, pins.UNIPROG_PID, 1, 7, "UP000001", "Uniprog", True)


@pytest.fixture(autouse=True)
def fakes(monkeypatch: pytest.MonkeyPatch) -> None:
    import pyftdi.gpio
    import pyftdi.i2c
    import pyftdi.spi

    FakeGpio.instances.clear()
    FakeBus.instances.clear()
    monkeypatch.setattr(pyftdi.gpio, "GpioMpsseController", FakeGpio)
    monkeypatch.setattr(pyftdi.i2c, "I2cController", FakeBus)
    monkeypatch.setattr(pyftdi.spi, "SpiController", FakeBus)


def test_entry_url_and_key() -> None:
    assert ENTRY.url == "ftdi://0x1209:0x0001:UP000001/1"
    assert ENTRY.configured and ENTRY.key == "UP000001"
    blank = uusb.UsbEntry(pins.FTDI_VID, pins.FT232H_PID, 1, 0x1A, "", "", False)
    assert blank.key == "USB 1:26" and blank.url == "ftdi://0x0403:0x6014:1:1a/1"
    assert not blank.configured


def test_gpio_session_opens_in_default_state() -> None:
    board = ftdi_board.FtdiBoard(ENTRY)
    session = board.open_gpio()
    gpio = FakeGpio.instances[-1]
    assert gpio.configured["initial"] == pins.DEFAULT
    assert gpio.configured["direction"] == pins.CONTROL_OUT
    assert session.control.read() == pins.DEFAULT | pins.VREF_OK
    session.control.write(0xFFFF, pins.LED_ACT)
    assert gpio.writes[-1] == pins.DEFAULT | pins.LED_ACT  # only output lines are driven
    session.control.write(0xFFFF, 0xFFFF)
    assert gpio.writes[-1] == pins.CONTROL_OUT
    assert board.read_eeprom()[:4] == bytes([0, 1, 2, 3])
    session.close()
    assert gpio.closed


def test_gpio_outputs_for_board_test() -> None:
    session = ftdi_board.FtdiBoard(ENTRY).open_gpio()
    gpio = FakeGpio.instances[-1]
    session.control.write(pins.DEFAULT | pins.MP_TCK, pins.CONTROL_OUT | pins.MP_TCK)
    assert not gpio.writes[-1] & pins.MP_TCK  # not an output yet
    session.control.set_outputs(pins.TEST_OUTPUTS)
    assert gpio.direction == pins.TEST_OUTPUTS
    assert gpio.writes[-1] & pins.MP_TCK
    with pytest.raises(ValueError):
        session.control.set_outputs(pins.TEST_OUTPUTS | pins.MP_TDO)


def test_i2c_session_sets_lines_before_the_first_transaction() -> None:
    session, bus = ftdi_board.FtdiBoard(ENTRY).open_i2c(100e3)
    fake = FakeBus.instances[-1]
    names = [name for name, _ in fake.calls]
    assert names[:4] == ["init", "configure", "set_gpio_direction", "write_gpio"]
    configure = dict(fake.calls)["configure"]
    assert configure["initial"] == pins.DEFAULT & ftdi_board.I2C_GPIO
    assert configure["direction"] == pins.CONTROL_OUT & ftdi_board.I2C_GPIO
    assert dict(fake.calls)["set_gpio_direction"] == (
        ftdi_board.I2C_GPIO,
        pins.CONTROL_OUT & 0xFFF8,
    )
    assert fake.gpio_value == pins.DEFAULT
    assert session.control.read() == pins.DEFAULT  # masked to the I2C session lines
    with pytest.raises(NackError):
        bus.write(0x51, b"\x00")
    assert bus.probe(0x50) and not bus.probe(0x51)
    assert bus.write_read(0x50, b"\x00", 4) == bytes(4)


def test_spi_session() -> None:
    session, _bus = ftdi_board.FtdiBoard(ENTRY).open_spi(6e6)
    fake = FakeBus.instances[-1]
    assert dict(fake.calls)["init"] == {"cs_count": 1}
    assert dict(fake.calls)["get_port"] == (0, 6e6, 0)
    assert fake.gpio_value == pins.DEFAULT
    session.close()
    assert fake.calls[-1][0] == "close"


def test_pyftdi_errors_become_device_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    from pyftdi.usbtools import UsbToolsError

    def fail(self: FakeGpio, url: str, **kwargs: Any) -> None:
        raise UsbToolsError("No USB device matches URL")

    monkeypatch.setattr(FakeGpio, "configure", fail)
    with pytest.raises(DeviceError) as info:
        ftdi_board.FtdiBoard(ENTRY).open_gpio()
    assert "No USB device" in info.value.details


class FakeUsbDevice:
    def __init__(self, error: BaseException | None = None) -> None:
        self.idVendor, self.idProduct = pins.UNIPROG_VID, pins.UNIPROG_PID
        self.iSerialNumber, self.iProduct = 3, 2
        self.bus, self.address = 1, 7
        self.error = error


def test_probe_reports_another_driver(monkeypatch: pytest.MonkeyPatch) -> None:
    import usb.util

    disposed: list[object] = []

    def get_string(device: FakeUsbDevice, index: int) -> str:
        if device.error:
            raise device.error
        return {3: "UP000001", 2: "Uniprog"}[index]

    monkeypatch.setattr(usb.util, "get_string", get_string)
    monkeypatch.setattr(usb.util, "dispose_resources", disposed.append)
    assert uusb.probe(FakeUsbDevice()) == (True, "UP000001", "Uniprog")
    assert uusb.probe(FakeUsbDevice(NotImplementedError())) == (False, "", "")
    assert uusb.probe(FakeUsbDevice(usb.core.USBError("Access denied"))) == (False, "", "")
    assert len(disposed) == 3  # handle released every time (WinUSB: one handle)


def test_provider_keeps_information_of_an_open_board(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = [ENTRY]
    monkeypatch.setattr(uusb, "enumerate_devices", lambda: list(seen))
    provider = ftdi_board.FtdiProvider()
    [info] = provider.scan()
    assert (info.serial, info.configured, info.driver_ok) == ("UP000001", True, True)
    monkeypatch.setattr("pyftdi.usbtools.UsbTools.flush_cache", lambda: None)
    provider.open("UP000001")
    # While this program holds the device, a new probe cannot read its strings.
    seen[:] = [uusb.UsbEntry(pins.UNIPROG_VID, pins.UNIPROG_PID, 1, 7, "", "", False)]
    [info] = provider.scan()
    assert (info.serial, info.driver_ok) == ("UP000001", True)
    with pytest.raises(DeviceError):
        provider.open("UP999999")


def test_provider_reports_unconfigured_device(monkeypatch: pytest.MonkeyPatch) -> None:
    blank = uusb.UsbEntry(pins.FTDI_VID, pins.FT232H_PID, 1, 9, "", "", False)
    monkeypatch.setattr(uusb, "enumerate_devices", lambda: [blank])
    [info] = ftdi_board.FtdiProvider().scan()
    assert not info.configured and not info.driver_ok
    assert (info.vid, info.pid) == (pins.FTDI_VID, pins.FT232H_PID)
    assert info.description == "FT232H (inny sterownik)"


def test_eeprom_write_uses_the_whole_image() -> None:
    board = ftdi_board.FtdiBoard(ENTRY)
    board.write_eeprom(bytes(256))  # short GPIO session when none is open
    gpio = FakeGpio.instances[-1]
    assert gpio.eeprom_written == (bytes(256), False)
    assert gpio.closed
    with pytest.raises(DeviceError):
        board.write_eeprom(bytes(10))
