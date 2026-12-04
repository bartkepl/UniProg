"""RFC 2217 bridge to the UART of the programmer (ADR 0016, step U-4).

A TCP server on 127.0.0.1 only, one client at a time (esptool ``--port
rfc2217://127.0.0.1:<port>``, terminal programs). Telnet / RFC 2217 handling comes from
pyserial (``serial.rfc2217.PortManager``); the serial side is the job's ``UartLink``.

Control lines follow the two-transistor auto-reset circuit of ESP boards (esptool
convention): RTS alone -> reset (pin 10), DTR alone -> AUX = 0 (pin 7: GPIO0), both or
none -> lines released. A client sets the two lines with separate commands, so a new
state is applied after ``SETTLE_S`` without further changes: the passing state between
the two commands (e.g. both active in the classic reset sequence) is skipped, as the EN
capacitor skips it on the board.

While the bridge runs, its thread is the only user of the link: the device thread is
inside the job or waits in the bridge session.
"""

import logging
import select
import socket
import threading
import time

from serial import rfc2217

from uniprog.core.uart_entry import UartLink
from uniprog.errors import DeviceError

log = logging.getLogger(__name__)

HOST = "127.0.0.1"
POLL_S = 0.005
READ_CHUNK = 4096
SETTLE_S = 0.08
"""Longer than the 50 ms acknowledgement poll of the pyserial RFC 2217 client between two
line commands (esptool and terminals change DTR and RTS one after the other)."""


class BridgeSerial:
    """The attributes ``rfc2217.PortManager`` reads and sets on its serial port."""

    def __init__(self, link: UartLink) -> None:
        self._link = link
        self._rts = False
        self._dtr = False
        self.bytesize = 8
        self.parity = "N"
        self.stopbits = 1
        self.rtscts = False
        self.xonxoff = False
        self.break_condition = False
        self.cts = True
        self.dsr = True
        self.ri = False
        self.cd = True
        self.changed_at = 0.0
        self.changes: list[tuple[bool, bool | None]] = []
        """Line states applied (reset, aux), for logs and tests."""

    @property
    def baudrate(self) -> int:
        return self._link.baudrate

    @baudrate.setter
    def baudrate(self, value: int) -> None:
        if value and value != self._link.baudrate:
            self._link.set_baudrate(int(value))

    @property
    def rts(self) -> bool:
        return self._rts

    @rts.setter
    def rts(self, value: bool) -> None:
        self._rts = bool(value)
        self.changed_at = time.perf_counter()

    @property
    def dtr(self) -> bool:
        return self._dtr

    @dtr.setter
    def dtr(self, value: bool) -> None:
        self._dtr = bool(value)
        self.changed_at = time.perf_counter()

    def target_state(self) -> tuple[bool, bool | None]:
        """(reset, aux) of the auto-reset circuit for the current RTS and DTR."""
        reset = self._rts and not self._dtr
        aux = False if self._dtr and not self._rts else None
        return reset, aux

    def apply(self, now: float) -> None:
        """Apply the line state once it has been stable for ``SETTLE_S``."""
        if now - self.changed_at < SETTLE_S:
            return
        state = self.target_state()
        if state != self._link.held:
            self._link.set_pins(*state)
            self.changes.append(state)

    def reset_input_buffer(self) -> None:
        if self._link.held == (False, None):
            self._link.port.purge()

    def reset_output_buffer(self) -> None:
        pass


class _Connection:
    def __init__(self, sock: socket.socket) -> None:
        self._sock = sock
        self._lock = threading.Lock()

    def write(self, data: bytes) -> None:
        with self._lock:
            self._sock.sendall(data)


class Rfc2217Bridge:
    def __init__(self, link: UartLink, port: int = 0) -> None:
        """``port`` 0 picks a free port; the chosen one is in ``port``."""
        self._link = link
        self.serial = BridgeSerial(link)
        self._server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # Windows: SO_REUSEADDR would let two servers share the port; exclusive use instead.
        exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
        if exclusive is not None:
            self._server.setsockopt(socket.SOL_SOCKET, exclusive, 1)
        else:
            self._server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self._server.bind((HOST, port))
        except OSError as exc:
            self._server.close()
            raise DeviceError(f"Port TCP {port} jest zajęty.", str(exc)) from exc
        self._server.listen(1)
        self._server.settimeout(0.1)
        self.port: int = self._server.getsockname()[1]
        self.error: DeviceError | None = None
        self.clients = 0
        self.connected = False
        self._running = False
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._serve, name="rfc2217", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(2.0)
            self._thread = None
        self._server.close()

    def _serve(self) -> None:
        try:
            while self._running:
                try:
                    client, _ = self._server.accept()
                except TimeoutError:
                    continue
                self.clients += 1
                self.connected = True
                try:
                    self._session(client)
                finally:
                    self.connected = False
                    client.close()
                    if self._link.held != (False, None):
                        self._link.set_pins(False, None)
        except DeviceError as exc:
            self.error = exc
            log.warning("RFC 2217 bridge stopped: %s (%s)", exc.message, exc.details)
        except Exception as exc:  # reported through ``error``
            self.error = DeviceError("Most RFC 2217 przerwany.", str(exc))
            log.exception("RFC 2217 bridge failed")

    def _session(self, client: socket.socket) -> None:
        client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        connection = _Connection(client)
        manager = rfc2217.PortManager(self.serial, connection)
        pending = bytearray()
        while self._running:
            readable, _, _ = select.select([client], [], [], POLL_S)
            if readable:
                try:
                    data = client.recv(READ_CHUNK)
                except OSError:
                    return
                if not data:
                    return
                for chunk in manager.filter(data):
                    pending += chunk
            self.serial.apply(time.perf_counter())
            if self._link.held != (False, None):
                continue  # lines held in the GPIO session: UART closed until released
            port = self._link.port
            if pending:
                port.write(bytes(pending))
                pending.clear()
            received = port.read(READ_CHUNK, 0)
            if received:
                try:
                    connection.write(b"".join(manager.escape(received)))
                except OSError:
                    return
