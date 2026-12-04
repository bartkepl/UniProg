"""Licences of the program and its dependencies (ADR 0007, ADR 0010, WF-93, WN-07).

The text files in this package are shown in "O programie" and are copied into the
installation folder by the build.
"""

import importlib.metadata
from dataclasses import dataclass
from importlib import resources


@dataclass(frozen=True)
class Dependency:
    distribution: str
    title: str
    license: str
    texts: tuple[str, ...]
    """File names in this package."""
    url: str

    @property
    def version(self) -> str:
        try:
            return importlib.metadata.version(self.distribution)
        except importlib.metadata.PackageNotFoundError:
            return "?"


DEPENDENCIES: tuple[Dependency, ...] = (
    Dependency(
        "PySide6",
        "Qt for Python (PySide6, Shiboken6, Qt)",
        "LGPL-3.0",
        ("LGPL-3.0.txt", "GPL-3.0.txt"),
        "https://www.qt.io/qt-for-python",
    ),
    Dependency(
        "pyftdi",
        "pyftdi",
        "BSD-3-Clause",
        ("BSD-3-Clause-pyftdi.txt",),
        "https://github.com/eblot/pyftdi",
    ),
    Dependency(
        "pyserial",
        "pySerial",
        "BSD-3-Clause",
        ("BSD-3-Clause-pyserial.txt",),
        "https://github.com/pyserial/pyserial",
    ),
    Dependency(
        "pyusb",
        "PyUSB",
        "BSD-3-Clause",
        ("BSD-3-Clause-pyusb.txt",),
        "https://github.com/pyusb/pyusb",
    ),
    Dependency(
        "libusb-package",
        "libusb-package (biblioteka libusb-1.0)",
        "Apache-2.0 (libusb: LGPL-2.1)",
        ("Apache-2.0-libusb-package.txt", "LGPL-2.1.txt"),
        "https://github.com/pyocd/libusb-package",
    ),
    Dependency(
        "tomli_w", "tomli-w", "MIT", ("MIT-tomli-w.txt",), "https://github.com/hukkin/tomli-w"
    ),
    Dependency(
        "velopack", "Velopack", "MIT", ("MIT-velopack.txt",), "https://github.com/velopack/velopack"
    ),
)
PYTHON_LICENSE = "PSF-2.0-Python.txt"
"""Interpreter bundled by PyInstaller (PSF-2.0 and the licences listed in the text)."""


def text(name: str) -> str:
    return (resources.files(__package__) / name).read_text(encoding="utf-8")


def available_texts() -> list[str]:
    return sorted(e.name for e in resources.files(__package__).iterdir() if e.name.endswith(".txt"))
