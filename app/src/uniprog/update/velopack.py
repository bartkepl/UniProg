"""Velopack start-up hooks and update manager (ADR 0008)."""

import sys


def run_startup_hooks() -> None:
    """Run Velopack installer/update hooks; must be the first call in the program.

    Only the packaged program (PyInstaller, ``sys.frozen``) is installed by Velopack;
    in development and tests there is nothing to hook.
    """
    if not getattr(sys, "frozen", False):
        return
    import velopack

    velopack.App().run()
