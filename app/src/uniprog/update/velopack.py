"""Velopack start-up hooks and program updates (ADR 0008, WF-91, WF-92).

Updates come only from public GitHub Releases of the repository (no access token).
"""

import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

log = logging.getLogger(__name__)

REPO_URL = "https://github.com/bartkepl/UniProg"


def run_startup_hooks() -> None:
    """Run Velopack installer/update hooks; must be the first call in the program.

    Only the packaged program (PyInstaller, ``sys.frozen``) is installed by Velopack;
    in development and tests there is nothing to hook.
    """
    if not getattr(sys, "frozen", False):
        return
    import velopack

    velopack.App().run()


@dataclass(frozen=True)
class UpdateCheck:
    current: str
    available: str
    notes: str
    handle: Any
    """velopack.UpdateInfo, passed back to download/apply."""


def _manager() -> Any | None:
    """UpdateManager of the installed program, None in development or portable runs."""
    if not getattr(sys, "frozen", False):
        return None
    import velopack

    try:
        return velopack.UpdateManager(velopack.GithubSource(REPO_URL))
    except Exception as exc:  # NotInstalled and similar: running outside the installer
        log.info("Updates unavailable: %s", exc)
        return None


def updates_supported() -> bool:
    return _manager() is not None


def check() -> UpdateCheck | None:
    """Newer version available on GitHub Releases, or None (also when offline)."""
    manager = _manager()
    if manager is None:
        return None
    info = manager.check_for_updates()
    if info is None:
        return None
    target = info.TargetFullRelease
    return UpdateCheck(manager.get_current_version(), target.Version, target.NotesMarkdown, info)


def download_and_restart(update: UpdateCheck, progress: Callable[[int], None]) -> None:
    manager = _manager()
    if manager is None:
        return
    manager.download_updates(update.handle, progress)
    manager.apply_updates_and_restart(update.handle)
