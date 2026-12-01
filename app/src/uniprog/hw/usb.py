"""libusb backend set-up, device enumeration, driver diagnosis (doc/app/sprzet.md, 7).

Enumeration uses pyusb directly instead of ``pyftdi.UsbTools.find_all``: the pyftdi
helper reads the serial number string, which fails for a device bound to another
driver (FTDI VCP/D2XX) and would hide it. Here such a device is reported with
``driver_ok = False`` so the program can explain what to install (ADR 0011).
"""

import contextlib
import logging
import os
from dataclasses import dataclass
from typing import Any

from uniprog.errors import DeviceError
from uniprog.hw import pins

log = logging.getLogger(__name__)

_ready = False

IDENTITIES: tuple[tuple[int, int], ...] = (
    (pins.UNIPROG_VID, pins.UNIPROG_PID),
    (pins.FTDI_VID, pins.FT232H_PID),
)


@dataclass(frozen=True)
class UsbEntry:
    """One FT232H-based device seen on the bus."""

    vid: int
    pid: int
    bus: int
    address: int
    serial: str
    product: str
    driver_ok: bool

    @property
    def configured(self) -> bool:
        """EEPROM holds the Uniprog identity (VID/PID pair, ADR 0014)."""
        return (self.vid, self.pid) == (pins.UNIPROG_VID, pins.UNIPROG_PID)

    @property
    def key(self) -> str:
        """Selector used by the program: serial number or bus position when it has none."""
        return self.serial or f"USB {self.bus}:{self.address}"

    @property
    def url(self) -> str:
        """pyftdi URL of interface A (requires ``setup()`` for the Uniprog pair)."""
        selector = self.serial if self.serial else f"{self.bus:x}:{self.address:x}"  # pyftdi: hex
        return f"ftdi://0x{self.vid:04x}:0x{self.pid:04x}:{selector}/1"


def setup() -> None:
    """Make libusb from ``libusb-package`` visible to pyusb and pyftdi; register the
    Uniprog VID/PID in pyftdi. Idempotent."""
    global _ready
    if _ready:
        return
    try:
        import libusb_package

        library = libusb_package.get_library_path()
        if library is not None:
            directory = os.path.dirname(str(library))
            if directory not in os.environ.get("PATH", ""):
                os.environ["PATH"] = directory + os.pathsep + os.environ.get("PATH", "")
    except ImportError:  # pragma: no cover - dependency is always installed
        log.warning("libusb-package not available, relying on a system libusb")
    from pyftdi.ftdi import Ftdi

    with contextlib.suppress(ValueError):  # already registered
        Ftdi.add_custom_vendor(pins.UNIPROG_VID, "uniprog")
    with contextlib.suppress(ValueError):
        Ftdi.add_custom_product(pins.UNIPROG_VID, pins.UNIPROG_PID, "uniprog")
    _ready = True


def _backend() -> Any:
    import libusb_package

    backend = libusb_package.get_libusb1_backend()
    if backend is None:
        raise DeviceError("Brak biblioteki libusb.", "libusb_package.get_libusb1_backend")
    return backend


def _string(device: Any, index: int) -> str:
    import usb.util

    if not index:
        return ""
    value = usb.util.get_string(device, index)
    return str(value or "")


def probe(device: Any) -> tuple[bool, str, str]:
    """Read serial number and product strings; (driver_ok, serial, product).

    On Windows libusb cannot talk to a device bound to a non-WinUSB driver: the
    string request fails with NotImplementedError (LIBUSB_ERROR_NOT_SUPPORTED) or
    USBError (access denied)."""
    import usb.core
    import usb.util

    try:
        serial = _string(device, device.iSerialNumber)
        product = _string(device, device.iProduct)
    except (NotImplementedError, usb.core.USBError, ValueError) as exc:
        log.debug("Device %04x:%04x not accessible: %s", device.idVendor, device.idProduct, exc)
        return False, "", ""
    finally:
        # WinUSB allows one open handle: release it before pyftdi opens the device.
        usb.util.dispose_resources(device)
    return True, serial, product


def enumerate_devices() -> list[UsbEntry]:
    """FT232H devices with the Uniprog pair or the factory pair (empty EEPROM)."""
    setup()
    import usb.core

    entries: list[UsbEntry] = []
    try:
        backend = _backend()
        for vid, pid in IDENTITIES:
            for device in usb.core.find(
                find_all=True, idVendor=vid, idProduct=pid, backend=backend
            ):
                driver_ok, serial, product = probe(device)
                entries.append(
                    UsbEntry(
                        vid,
                        pid,
                        int(device.bus or 0),
                        int(device.address or 0),
                        serial,
                        product,
                        driver_ok,
                    )
                )
    except usb.core.USBError as exc:
        raise DeviceError("Błąd wyszukiwania urządzeń USB.", str(exc)) from exc
    return sorted(entries, key=lambda e: (not e.configured, e.key))
