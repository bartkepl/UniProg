"""Background calls with results delivered in the GUI thread (network, installation)."""

import logging
import threading
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Signal

log = logging.getLogger(__name__)


class _Relay(QObject):
    done = Signal(object)
    failed = Signal(object)
    progress = Signal(float, str)


class Background:
    """Runs ``work(progress)`` in a thread; callbacks run in the GUI thread."""

    def __init__(
        self,
        work: Callable[[Callable[[float, str], None]], Any],
        on_done: Callable[[Any], None],
        on_error: Callable[[Exception], None],
        on_progress: Callable[[float, str], None] | None = None,
    ) -> None:
        self.relay = _Relay()
        self.relay.done.connect(on_done)
        self.relay.failed.connect(on_error)
        if on_progress is not None:
            self.relay.progress.connect(on_progress)
        self.cancelled = threading.Event()
        self._work = work
        self.thread = threading.Thread(target=self._run, name="background", daemon=True)

    def start(self) -> "Background":
        self.thread.start()
        return self

    def _run(self) -> None:
        try:
            result = self._work(lambda f, t: self.relay.progress.emit(f, t))
        except Exception as exc:
            log.info("Background task failed: %s", exc)
            self.relay.failed.emit(exc)
            return
        self.relay.done.emit(result)
