"""Adapter: events from the device thread -> Qt signal in the main thread (ADR 0009)."""

from PySide6.QtCore import QObject, Signal

from uniprog.core.events import Event


class EventBridge(QObject):
    """``post`` may be called from any thread; ``received`` is delivered in the GUI thread."""

    received = Signal(object)

    def post(self, item: Event) -> None:
        # Emitting from a foreign thread queues the call to receivers in the GUI thread.
        self.received.emit(item)
