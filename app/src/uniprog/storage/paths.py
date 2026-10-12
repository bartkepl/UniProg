"""User data directories: %LocalAppData%\\Uniprog (WN-09).

``UNIPROG_HOME`` overrides the base directory (tests, portable runs).
"""

import os
from pathlib import Path

APP_DIR_NAME = "Uniprog"


def app_dir() -> Path:
    override = os.environ.get("UNIPROG_HOME")
    if override:
        return Path(override)
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / APP_DIR_NAME


def settings_file() -> Path:
    return app_dir() / "settings.toml"


def logs_dir() -> Path:
    return app_dir() / "logs"


def tools_dir() -> Path:
    return app_dir() / "tools"


def profiles_dir() -> Path:
    """User profiles that extend or replace the built-in ones."""
    return app_dir() / "profiles"
