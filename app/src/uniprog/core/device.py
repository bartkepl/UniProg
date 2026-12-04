"""DeviceService: owner of the programmer (doc/app/architektura.md, chapters 2-3).

The only thread that calls ``Board`` objects. Commands from the GUI are queued with
``submit``-like methods; results are published as events through ``listener``.
Every job ends with the default GPIO state (WN-04), also after errors and
cancellation.
"""

import logging
import queue
import shutil
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from uniprog.core import interlocks, uart
from uniprog.core.events import (
    BoardTestState,
    BridgeState,
    DeviceState,
    EepromRead,
    EepromWritten,
    Event,
    JobFinished,
    JobProgress,
    JobStarted,
    LinesChanged,
    LogLine,
    StateChanged,
    UartData,
    UartLoopback,
    UartState,
    VariantDetected,
)
from uniprog.core.jobs import Job, JobContext, JobResult, new_workdir, run_steps
from uniprog.core.uart_bridge import Rfc2217Bridge
from uniprog.core.uart_entry import UartLink
from uniprog.errors import CancelledError, DeviceError, InterlockError, UniprogError
from uniprog.hw import pins, variant
from uniprog.hw.board import Board, BoardProvider, DeviceInfo, Session, UartPort

log = logging.getLogger(__name__)

POLL_INTERVAL_S = 0.5
SCAN_INTERVAL_S = 1.0
UART_POLL_S = 0.02
UART_CHUNK = 4096


class DeviceService:
    def __init__(
        self,
        provider: BoardProvider,
        listener: Callable[[Event], None],
        job_log: Callable[[dict[str, Any]], None] | None = None,
        poll_interval_s: float = POLL_INTERVAL_S,
        detect_variant: bool = True,
    ) -> None:
        self._provider = provider
        self._listener = listener
        self._job_log = job_log
        self._poll_interval = poll_interval_s
        self._commands: queue.Queue[Callable[[], None] | None] = queue.Queue()
        self._cancel = threading.Event()
        self._thread: threading.Thread | None = None
        self._board: Board | None = None
        self._session: Session | None = None
        self._bus_session: Session | None = None
        self._uart_link: UartLink | None = None
        self._last_lines: int | None = None
        self._last_scan = 0.0
        self.devices: list[DeviceInfo] = []
        self.serial = ""
        self.state = DeviceState.NONE
        self.busy = False
        self.last_result: JobResult | None = None
        self.testing = False
        """Board test active: the GPIO session holds a test state instead of DEFAULT."""
        self._detect_on_open = detect_variant
        self._uart: UartPort | None = None
        self._uart_software = False
        self._bridge: Rfc2217Bridge | None = None
        self._bridge_link: UartLink | None = None

    # --- public API (any thread) ------------------------------------------------

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="device", daemon=True)
        self._thread.start()
        self._commands.put(self._scan)

    def stop(self, timeout_s: float = 5.0) -> None:
        self._cancel.set()
        self._commands.put(None)
        if self._thread is not None:
            self._thread.join(timeout_s)
            self._thread = None

    def select(self, serial: str) -> None:
        self._commands.put(lambda: self._select(serial))

    def refresh(self) -> None:
        self._commands.put(self._scan)

    def submit(self, job: Job) -> bool:
        """Queue a job; False when another job is running."""
        if self.busy:
            return False
        self.busy = True
        self._cancel.clear()
        self._commands.put(lambda: self._run_job(job))
        return True

    def cancel(self) -> None:
        self._cancel.set()

    def read_eeprom(self) -> None:
        """Read the configuration EEPROM; result as ``EepromRead``."""
        self._commands.put(self._read_eeprom)

    def write_eeprom(self, image: bytes, backup_dir: Path) -> None:
        """Write the whole EEPROM image after saving the current one to ``backup_dir``;
        result as ``EepromWritten`` (WF-04, doc/app/sprzet.md 6)."""
        self._commands.put(lambda: self._write_eeprom(image, backup_dir))

    def apply_test_state(self, value: int, outputs: int = pins.CONTROL_OUT) -> None:
        """Board test: drive ``value`` on ``outputs`` (sprzet.md, 5; doc/uniprog.md 18)."""
        self._commands.put(lambda: self._apply_test_state(value, outputs))

    def end_test(self) -> None:
        """Leave the board test: default outputs and DEFAULT state (WN-04)."""
        self._commands.put(self._end_test)

    @property
    def uart_open(self) -> bool:
        return self._uart is not None

    def detect_variant(self) -> None:
        """R59 detection (hw/variant.py); result as ``VariantDetected``."""
        self._commands.put(self._detect_variant)

    def open_uart(self, baudrate: int, software: bool = False) -> None:
        """UART session (ADR 0015, ADR 0016): FT232H UART or, with ``software``, the
        synchronous bitbang transport; result as ``UartState``."""
        self._commands.put(lambda: self._open_uart(baudrate, software))

    def uart_write(self, data: bytes) -> None:
        self._commands.put(lambda: self._uart_call(lambda port: port.write(data)))

    def uart_set_baudrate(self, baudrate: int) -> None:
        def run(port: UartPort) -> None:
            refusal = uart.baud_refusal(baudrate, self._uart_software)
            if refusal:
                self._emit(UartState(True, port.baudrate, refusal, self._uart_software))
                return
            actual = port.set_baudrate(baudrate)
            self._emit(UartState(True, actual, software=self._uart_software))

        self._commands.put(lambda: self._uart_call(run))

    def uart_loopback(self, bauds: tuple[int, ...] | None = None) -> None:
        """Loopback test; default rates depend on the transport (core/uart.py)."""

        def run(port: UartPort) -> None:
            chosen = bauds or uart.loopback_bauds(self._uart_software)
            self._emit(UartLoopback(tuple(uart.run_loopback(port, chosen))))

        self._commands.put(lambda: self._uart_call(run))

    def close_uart(self) -> None:
        """Leave the UART session: GPIO session with DEFAULT (WN-04)."""
        self._commands.put(self._close_uart)

    @property
    def bridge_open(self) -> bool:
        return self._bridge is not None

    def open_bridge(self, port: int, baudrate: int, software: bool = False) -> None:
        """RFC 2217 bridge session on 127.0.0.1:``port`` (ADR 0016, U-4); result as
        ``BridgeState``. While it runs, the bridge thread owns the programmer."""
        self._commands.put(lambda: self._open_bridge(port, baudrate, software))

    def close_bridge(self) -> None:
        self._commands.put(self._close_bridge)

    def call(self, function: Callable[[], None]) -> None:
        """Run a function in the device thread (simulator controls, tests)."""
        self._commands.put(function)

    # --- device thread ------------------------------------------------------------

    def _emit(self, event: Event) -> None:
        try:
            self._listener(event)
        except Exception:  # listener errors must not stop the device thread
            log.exception("Event listener failed")

    def _set_state(self, state: DeviceState, message: str = "") -> None:
        if state is not self.state or message:
            self.state = state
            self._emit(StateChanged(state, self.serial, message))

    def _loop(self) -> None:
        while True:
            serving = self._uart is not None or self._bridge is not None
            timeout = UART_POLL_S if serving else self._poll_interval
            try:
                command = self._commands.get(timeout=timeout)
            except queue.Empty:
                command = self._idle_tick
            if command is None:
                break
            try:
                command()
            except Exception:
                log.exception("Device command failed")
        self._drop_uart()
        self._stop_bridge()
        self._close_session()

    def _idle_tick(self) -> None:
        if self._bridge is not None:
            error = self._bridge.error
            if error is not None:  # a lost programmer shows up when the session reopens
                self._close_bridge(error.message)
        elif self._uart is not None:
            self._uart_call(self._uart_receive)
        elif self.state is DeviceState.IDLE:
            self._poll()
        elif time.monotonic() - self._last_scan > SCAN_INTERVAL_S:
            self._scan()

    def _scan(self) -> None:
        self._last_scan = time.monotonic()
        previous = self.devices
        try:
            self.devices = self._provider.scan()
        except UniprogError as exc:
            log.warning("Scan failed: %s", exc.message)
            self.devices = []
        serials = [d.serial for d in self.devices]
        if self.serial not in serials:
            self.serial = serials[0] if serials else ""
        state = self.state
        self._open_selected()
        if self.devices != previous and self.state is state:
            self._emit(StateChanged(self.state, self.serial))  # device list changed

    def _select(self, serial: str) -> None:
        if serial == self.serial and self._session is not None:
            return
        self._close_session()
        self._board = None
        self.serial = serial
        self._open_selected()

    def _open_selected(self) -> None:
        info = next((d for d in self.devices if d.serial == self.serial), None)
        if info is None:
            self._close_session()
            self._board = None
            self._set_state(DeviceState.NONE)
            return
        if self._session is not None:
            return
        if not info.driver_ok:
            self._set_state(DeviceState.DRIVER_ERROR)
            return
        self._set_state(DeviceState.DETECTED)
        try:
            self._board = self._provider.open(info.serial)
            self._open_session()
        except DeviceError as exc:
            self._lost(exc)
            return
        self._set_state(DeviceState.IDLE)
        self._poll()
        if self._detect_on_open and self._session is not None:
            self._detect_variant(quiet=True)

    def _open_session(self) -> None:
        assert self._board is not None
        self._session = self._board.open_gpio()
        self._session.control.write(pins.DEFAULT, pins.CONTROL_OUT)
        self._last_lines = None

    def _close_session(self) -> None:
        if self._session is not None:
            try:
                self._session.control.write(pins.DEFAULT, pins.CONTROL_OUT)
                self._session.close()
            except DeviceError:
                pass
            self._session = None

    def _lost(self, exc: DeviceError) -> None:
        log.warning("Device lost: %s", exc.message)
        if self._session is not None:
            try:
                self._session.close()  # release the USB handle; the device is gone
            except Exception:
                log.debug("Session close after loss failed", exc_info=True)
        self._session = None
        self._board = None
        self._last_lines = None
        self.testing = False
        self._set_state(DeviceState.NONE, exc.message)

    def _read(self) -> int:
        assert self._session is not None
        return self._session.control.read()

    def _poll(self) -> None:
        if self._session is None:
            return
        try:
            value = self._read()
        except DeviceError as exc:
            self._lost(exc)
            return
        self._publish_lines(value)

    def _publish_lines(self, value: int, force: bool = False) -> None:
        inputs = pins.VREF_OK | pins.I2C_VCC_OK
        if self.testing:
            inputs |= pins.MP_TDO  # board test: TDO path check (doc/uniprog.md 18)
        if force or self._last_lines is None or (value ^ self._last_lines) & inputs:
            self._emit(
                LinesChanged(value, bool(value & pins.VREF_OK), bool(value & pins.I2C_VCC_OK))
            )
        self._last_lines = value

    def _read_eeprom(self) -> None:
        if self._board is None or self.state is not DeviceState.IDLE:
            self._emit(EepromRead(self.serial, None, "Programator nie jest gotowy."))
            return
        try:
            data = self._board.read_eeprom()
        except DeviceError as exc:
            self._emit(EepromRead(self.serial, None, exc.message))
            log.warning("EEPROM read failed: %s (%s)", exc.message, exc.details)
            return
        self._emit(EepromRead(self.serial, data))

    def _write_eeprom(self, image: bytes, backup_dir: Path) -> None:
        serial = self.serial
        if self._board is None or self.state is not DeviceState.IDLE or self.busy:
            self._emit(EepromWritten(serial, False, "Programator nie jest gotowy."))
            return
        if self.testing:
            self._emit(EepromWritten(serial, False, "Zakończ test płytki przed zapisem EEPROM."))
            return
        self.busy = True
        self._set_state(DeviceState.BUSY_INTERNAL)
        backup = ""
        try:
            old = self._board.read_eeprom()
            backup_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            path = backup_dir / f"eeprom-{serial.replace(':', '-')}-{stamp}.bin"
            path.write_bytes(old)
            backup = str(path)
            log.info("EEPROM backup %s: %s", serial, backup)
            self._board.write_eeprom(image)
            data = self._board.read_eeprom()
        except DeviceError as exc:
            log.warning("EEPROM write failed: %s (%s)", exc.message, exc.details)
            self.busy = False
            self._emit(EepromWritten(serial, False, exc.message, backup))
            self._record_eeprom(False, exc.message, backup)
            self._lost(exc)
            return
        except OSError as exc:
            message = f"Nie można zapisać kopii EEPROM: {exc}"
            self.busy = False
            self._finish_job(False)
            self._emit(EepromWritten(serial, False, message))
            return
        ok = data == bytes(image)
        message = (
            ""
            if ok
            else (
                "Odczyt po zapisie różni się od obrazu (adresy: "
                + ", ".join(f"0x{i:02X}" for i in range(len(image)) if data[i] != image[i])
                + ")."
            )
        )
        self.busy = False
        self._finish_job(False)
        self._record_eeprom(ok, message, backup)
        self._emit(EepromWritten(serial, ok, message, backup, data))

    def _record_eeprom(self, ok: bool, message: str, backup: str) -> None:
        if self._job_log is not None:
            self._job_log(
                {
                    "operation": "eeprom-write",
                    "file": backup,
                    "programmer": self.serial,
                    "result": "ok" if ok else "error",
                    "message": message,
                }
            )

    # --- board variant and UART (ADR 0015, ADR 0016) ---------------------------------

    def _detect_variant(self, quiet: bool = False) -> None:
        """``quiet``: automatic detection on open, skipped silently when not possible."""
        if self._session is None or self.state is not DeviceState.IDLE or self.busy:
            return
        if self.testing or not hasattr(self._session.control, "set_outputs"):
            return
        try:
            detection = variant.detect(self._session.control)  # type: ignore[arg-type]
            self._publish_lines(self._read(), force=True)
        except DeviceError as exc:
            self._lost(exc)
            return
        if quiet and detection is variant.Detection.NOT_POSSIBLE:
            return
        log.info("Board variant detection %s: %s", self.serial, detection.value)
        self._emit(VariantDetected(self.serial, detection))

    def _open_uart(self, baudrate: int, software: bool = False) -> None:
        if self._uart is not None:
            self._emit(UartState(True, self._uart.baudrate, software=self._uart_software))
            return
        refusal = uart.baud_refusal(baudrate, software)
        if refusal:
            self._emit(UartState(False, 0, refusal, software))
            return
        if self._session is None or self.state is not DeviceState.IDLE or self.busy:
            self._emit(UartState(False, 0, "Programator nie jest gotowy."))
            return
        if self.testing:
            self._emit(UartState(False, 0, "Zakończ test płytki przed sesją UART."))
            return
        assert self._board is not None
        try:
            lines = self._read()
            self._publish_lines(lines, force=True)
            interlocks.check(interlocks.Requirements(interlocks.Vref.REQUIRED), lines)
        except InterlockError as exc:
            self._emit(UartState(False, 0, exc.message))
            return
        except DeviceError as exc:
            self._lost(exc)
            return
        self.busy = True
        self._session.control.write(pins.DEFAULT, pins.CONTROL_OUT)
        self._close_session()
        try:
            if software:
                self._uart = self._board.open_soft_uart(baudrate)
            else:
                self._uart = self._board.open_uart(baudrate)
            self._uart_software = software
        except DeviceError as exc:
            self.busy = False
            self._emit(UartState(False, 0, exc.message))
            log.warning("UART open failed: %s (%s)", exc.message, exc.details)
            self._finish_job(True)
            return
        self._set_state(DeviceState.BUSY_INTERNAL)
        self._emit(UartState(True, self._uart.baudrate, software=software))

    def _uart_refusal(self) -> str:
        """Reason a UART or bridge session cannot start now; empty when it can."""
        if self._uart is not None or self._bridge is not None:
            return "Sesja UART jest już otwarta."
        if self._session is None or self.state is not DeviceState.IDLE or self.busy:
            return "Programator nie jest gotowy."
        if self.testing:
            return "Zakończ test płytki przed sesją UART."
        try:
            lines = self._read()
            self._publish_lines(lines, force=True)
            interlocks.check(interlocks.Requirements(interlocks.Vref.REQUIRED), lines)
        except InterlockError as exc:
            return exc.message
        return ""

    def _open_bridge(self, port: int, baudrate: int, software: bool) -> None:
        refusal = uart.baud_refusal(baudrate, software)
        try:
            refusal = refusal or self._uart_refusal()
        except DeviceError as exc:
            self._lost(exc)
            return
        if refusal:
            self._emit(BridgeState(False, port, refusal, software))
            return
        assert self._board is not None and self._session is not None
        self.busy = True
        self._session.control.write(pins.DEFAULT, pins.CONTROL_OUT)
        self._close_session()
        link = UartLink(self._board, baudrate, software=software)
        try:
            bridge = Rfc2217Bridge(link, port)
        except DeviceError as exc:
            self.busy = False
            self._emit(BridgeState(False, port, exc.message, software))
            self._finish_job(True)
            return
        bridge.start()
        self._bridge, self._bridge_link = bridge, link
        self._set_state(DeviceState.BUSY_INTERNAL)
        self._emit(BridgeState(True, bridge.port, software=software))

    def _stop_bridge(self) -> None:
        bridge, link = self._bridge, self._bridge_link
        self._bridge = self._bridge_link = None
        if bridge is not None:
            bridge.stop()
        if link is not None:
            try:
                link.close()
            except DeviceError:
                log.debug("Bridge link close failed", exc_info=True)

    def _close_bridge(self, message: str = "") -> None:
        if self._bridge is None:
            return
        port = self._bridge.port
        self._stop_bridge()
        self.busy = False
        self._finish_job(True)
        self._emit(BridgeState(False, port, message))

    def _uart_receive(self, port: UartPort) -> None:
        data = port.read(UART_CHUNK, 0)
        if data:
            self._emit(UartData(data))

    def _uart_call(self, action: Callable[[UartPort], None]) -> None:
        port = self._uart
        if port is None:
            return
        try:
            action(port)
        except DeviceError as exc:
            self._drop_uart()
            self.busy = False
            self._emit(UartState(False, 0, exc.message))
            self._lost(exc)

    def _drop_uart(self) -> None:
        port = self._uart
        self._uart = None
        if port is not None:
            try:
                port.close()
            except DeviceError:
                log.debug("UART close failed", exc_info=True)

    def _close_uart(self) -> None:
        if self._uart is None:
            return
        self._drop_uart()
        self.busy = False
        self._finish_job(True)
        self._emit(UartState(False))

    def _set_outputs(self, outputs: int) -> None:
        assert self._session is not None
        set_outputs = getattr(self._session.control, "set_outputs", None)
        if set_outputs is not None:
            set_outputs(outputs)
        elif outputs != pins.CONTROL_OUT:
            raise DeviceError("Sesja nie pozwala zmienić kierunku linii.", hex(outputs))

    def _apply_test_state(self, value: int, outputs: int) -> None:
        if self._session is None or self.state is not DeviceState.IDLE or self.busy:
            self._emit(BoardTestState(value, outputs, False, "Programator nie jest gotowy."))
            return
        try:
            lines = self._read()
            reason = interlocks.test_state_refusal(value, lines)
            if reason:
                self._emit(BoardTestState(value, outputs, False, reason))
                return
            self.testing = True
            self._set_outputs(outputs)
            self._session.control.write(value, outputs)
            self._publish_lines(self._read(), force=True)
        except DeviceError as exc:
            self._lost(exc)
            return
        except ValueError as exc:
            self._emit(BoardTestState(value, outputs, False, str(exc)))
            return
        self._emit(BoardTestState(value, outputs, True))

    def _end_test(self) -> None:
        self.testing = False
        if self._session is None:
            return
        try:
            self._session.control.write(pins.DEFAULT, pins.TEST_OUTPUTS)  # MPSSE lines low
            self._set_outputs(pins.CONTROL_OUT)
            self._publish_lines(self._read(), force=True)
        except DeviceError as exc:
            self._lost(exc)

    def _run_job(self, job: Job) -> None:
        start = time.monotonic()
        self._emit(JobStarted(job.title))
        workdir = new_workdir()
        ok = False
        cancelled = False
        message = ""
        ctx = JobContext(
            self.serial,
            progress=lambda f, t: self._emit(JobProgress(f, t)),
            log=lambda source, text, level: self._emit(LogLine(source, text, level)),
            cancelled=self._cancel.is_set,
            workdir=workdir,
        )
        released = False
        try:
            if self.state is not DeviceState.IDLE or self._session is None:
                raise DeviceError("Programator nie jest gotowy.", self.state.value)
            value = self._read()  # fresh read for BL-1 ... BL-5
            self._publish_lines(value, force=True)
            interlocks.check(job.requires, value)
            if self.testing:
                raise InterlockError("Zakończ test płytki przed operacją.")
            self._session.control.write(pins.DEFAULT, pins.CONTROL_OUT)
            if job.uses_tool:
                self._close_session()
                released = True
                self._set_state(DeviceState.RELEASED)
            elif job.bus:
                self._close_session()
                released = True
                self._open_bus(job, ctx)
                self._set_state(DeviceState.BUSY_INTERNAL)
            else:
                ctx.control = self._session.control
                self._set_state(DeviceState.BUSY_INTERNAL)
            run_steps(job, ctx)
            ok = True
            message = "OK"
        except CancelledError as exc:
            cancelled = True
            message = exc.message
        except UniprogError as exc:
            message = exc.message
            if exc.details:
                ctx.log(exc.details, level="debug")
            if isinstance(exc, DeviceError) and not released:
                self._lost(exc)
        except Exception as exc:  # programming error: report, keep the service alive
            log.exception("Job failed")
            message = f"Błąd wewnętrzny: {exc}"
        finally:
            self._close_bus()
            self._finish_job(released)
            shutil.rmtree(workdir, ignore_errors=True)
        duration = time.monotonic() - start
        result = JobResult(ok, cancelled, message, duration, dict(ctx.results))
        self.last_result = result
        ctx.log(message, level="info" if ok else "error")
        if self._job_log is not None and job.log_record:
            self._job_log(
                {
                    **job.log_record,
                    "programmer": self.serial,
                    "result": "ok" if ok else ("cancelled" if cancelled else "error"),
                    "duration_s": round(duration, 2),
                    "message": "" if ok else message,
                    **{k: v for k, v in ctx.results.items() if k in ("sha256",)},
                }
            )
        self.busy = False
        self._emit(JobFinished(job.title, ok, cancelled, message, duration))

    def _open_bus(self, job: Job, ctx: JobContext) -> None:
        """MPSSE allows one mode at a time: the bus session replaces the GPIO session."""
        assert self._board is not None
        if job.bus == "uart":
            link = UartLink(self._board, int(job.bus_hz), job.uart_line, job.uart_software)
            self._uart_link = link
            ctx.uart = link
            return
        if job.bus == "i2c":
            session, i2c = self._board.open_i2c(job.bus_hz)
            ctx.i2c = i2c
        else:
            session, spi = self._board.open_spi(job.bus_hz)
            ctx.spi = spi
        self._bus_session = session
        ctx.control = session.control
        session.control.write(pins.DEFAULT, pins.CONTROL_OUT)

    def _close_bus(self) -> None:
        link = self._uart_link
        self._uart_link = None
        if link is not None:
            try:
                link.close()
            except DeviceError as exc:
                log.warning("UART link close failed: %s", exc.message)
        session = self._bus_session
        self._bus_session = None
        if session is None:
            return
        try:
            session.control.write(pins.DEFAULT, pins.CONTROL_OUT)
            session.close()
        except DeviceError as exc:
            log.warning("Bus session close failed: %s", exc.message)

    def _finish_job(self, released: bool) -> None:
        """Return to the idle state with the default GPIO state (WN-04)."""
        if self._board is None:
            return
        try:
            if released or self._session is None:
                self._open_session()
            else:
                self._session.control.write(pins.DEFAULT, pins.CONTROL_OUT)
            self._set_state(DeviceState.IDLE)
            self._publish_lines(self._read(), force=True)
        except DeviceError as exc:
            self._lost(exc)
