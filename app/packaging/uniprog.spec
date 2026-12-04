# PyInstaller specification of the Uniprog program (ADR 0008).
# One-folder build: the Qt and libusb DLLs stay separate, replaceable files (LGPL).
# Run through packaging/build.py.

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, copy_metadata

ROOT = Path(SPECPATH).parent  # noqa: F821 (defined by PyInstaller)
SRC = ROOT / "src"

datas = collect_data_files("uniprog", includes=["**/*.toml", "**/*.svg", "**/*.txt"])
datas += collect_data_files("libusb_package")
# dist-info of the packages listed in the diagnostic report (importlib.metadata.version)
for package in ("PySide6", "pyftdi", "pyusb", "libusb-package", "velopack"):
    datas += copy_metadata(package)
binaries = collect_dynamic_libs("libusb_package")
hiddenimports = [
    "uniprog.tools.fakes.openocd",
    "uniprog.tools.fakes.openfpgaloader",
    "uniprog.tools.fakes.flashrom",
    "uniprog.tools.fakes.esptool",
    "serial.rfc2217",
    # loaded by name: pyftdi selects the pyusb backend with import_module()
    "usb.backend.libusb1",
    "pyftdi.gpio",
    "pyftdi.i2c",
    "pyftdi.spi",
]

a = Analysis(  # noqa: F821
    [str(SRC / "uniprog" / "__main__.py")],
    pathex=[str(SRC)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "pytest", "PySide6.Qt3DCore", "PySide6.QtWebEngineCore"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="uniprog",
    console=False,
    icon=str(ROOT / "packaging" / "uniprog.ico"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="uniprog")  # noqa: F821
