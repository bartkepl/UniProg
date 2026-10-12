import os
import sys
from pathlib import Path

import pytest

# GUI tests run without a display (CI, headless runs).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Compliance helpers (tests/docs.py) are imported as a plain module.
sys.path.insert(0, str(Path(__file__).parent))


@pytest.fixture(autouse=True)
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep settings and user profiles of every test in a temporary directory."""
    home = tmp_path / "uniprog-home"
    monkeypatch.setenv("UNIPROG_HOME", str(home))
    return home
