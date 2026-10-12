"""M0 smoke tests: package layout, layer rules, placeholder window."""

import subprocess
import sys

import uniprog

CORE_LAYERS = [
    "uniprog.hw",
    "uniprog.memories",
    "uniprog.targets",
    "uniprog.tools",
    "uniprog.core",
    "uniprog.storage",
]


def test_version_is_defined() -> None:
    assert uniprog.__version__


def test_core_layers_do_not_import_qt() -> None:
    """WN-06 / ADR 0009: only uniprog.gui may import Qt."""
    imports = "; ".join(f"import {name}" for name in CORE_LAYERS)
    check = "import sys; assert not [m for m in sys.modules if m.startswith('PySide6')]"
    subprocess.run([sys.executable, "-c", f"{imports}; {check}"], check=True)


def test_main_window_title(qtbot) -> None:  # type: ignore[no-untyped-def]
    from uniprog.gui.app import create_main_window

    window = create_main_window(simulated=True)
    qtbot.addWidget(window)
    assert "symulacja" in window.windowTitle()
