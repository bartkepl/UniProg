"""DeviceService on the simulator: states, polling, jobs, interlocks (ADR 0009, WN-03 - WN-05)."""

import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from uniprog.core import operations
from uniprog.core.device import DeviceService
from uniprog.core.events import (
    DeviceState,
    Event,
    JobFinished,
    JobProgress,
    LinesChanged,
    LogLine,
    StateChanged,
)
from uniprog.core.interlocks import Requirements, Vref
from uniprog.core.jobs import Job, JobContext
from uniprog.errors import UniprogError
from uniprog.hw import pins
from uniprog.hw.sim import SimProvider
from uniprog.storage import joblog
from uniprog.targets import loader
from uniprog.tools import locate

PROFILES = {p.id: p for p in loader.load_builtin()[0]}


class Recorder:
    def __init__(self) -> None:
        self.events: list[Event] = []
        self.lock = threading.Lock()

    def __call__(self, event: Event) -> None:
        with self.lock:
            self.events.append(event)

    def of(self, kind: type) -> list[Event]:
        with self.lock:
            return [e for e in self.events if isinstance(e, kind)]

    def wait(self, predicate: Callable[[], bool], timeout: float = 10.0) -> None:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if predicate():
                return
            time.sleep(0.01)
        raise AssertionError("condition not reached")


@pytest.fixture
def service():  # type: ignore[no-untyped-def]
    provider = SimProvider()
    recorder = Recorder()
    records: list[dict[str, object]] = []
    svc = DeviceService(provider, recorder, records.append, poll_interval_s=0.02)
    svc.start()
    recorder.wait(lambda: svc.state is DeviceState.IDLE)
    yield svc, provider, recorder, records
    svc.stop()


def run_job(svc: DeviceService, recorder: Recorder, job: Job) -> JobFinished:
    before = len(recorder.of(JobFinished))
    assert svc.submit(job)
    recorder.wait(lambda: len(recorder.of(JobFinished)) > before)
    finished = recorder.of(JobFinished)[-1]
    assert isinstance(finished, JobFinished)
    return finished


class FnStep:
    weight = 1.0

    def __init__(self, fn: Callable[[JobContext], None], title: str = "krok") -> None:
        self.fn = fn
        self.title = title

    def run(self, ctx: JobContext) -> None:
        self.fn(ctx)


def test_starts_idle_with_default_state(service) -> None:  # type: ignore[no-untyped-def]
    _svc, provider, recorder, _ = service
    assert provider.board.is_open
    assert provider.board.lines.value & pins.CONTROL_OUT == pins.DEFAULT
    assert recorder.of(LinesChanged)


def test_polling_reports_vref_change(service) -> None:  # type: ignore[no-untyped-def]
    _svc, provider, recorder, _ = service
    provider.board.set_input(pins.VREF_OK, True)
    recorder.wait(lambda: any(e.vref_ok for e in recorder.of(LinesChanged)))


def test_interlock_bl1_blocks_without_vref(service) -> None:  # type: ignore[no-untyped-def]
    svc, _provider, recorder, _ = service
    ran = []
    job = Job("x", [FnStep(lambda c: ran.append(1))], Requirements(Vref.REQUIRED))
    finished = run_job(svc, recorder, job)
    assert not finished.ok and "VREF" in finished.message and not ran
    assert svc.state is DeviceState.IDLE


def test_internal_job_returns_to_default(service) -> None:  # type: ignore[no-untyped-def]
    svc, provider, recorder, _ = service

    def drive(ctx: JobContext) -> None:
        assert svc.state is DeviceState.BUSY_INTERNAL
        assert svc._session is not None
        svc._session.control.write(pins.I2C_ACTIVE, pins.CONTROL_OUT)
        raise UniprogError("awaria")

    finished = run_job(svc, recorder, Job("x", [FnStep(drive)]))
    assert not finished.ok and finished.message == "awaria"
    assert provider.board.lines.value & pins.CONTROL_OUT == pins.DEFAULT  # WN-04
    assert svc.state is DeviceState.IDLE


def test_tool_job_releases_and_reopens(service) -> None:  # type: ignore[no-untyped-def]
    svc, provider, recorder, _ = service
    seen: list[bool] = []
    job = Job("x", [FnStep(lambda c: seen.append(provider.board.is_open))], uses_tool=True)
    finished = run_job(svc, recorder, job)
    assert finished.ok and seen == [False]
    assert provider.board.is_open and svc.state is DeviceState.IDLE
    states = [e.state for e in recorder.of(StateChanged)]
    assert DeviceState.RELEASED in states


def test_cancel_between_steps(service) -> None:  # type: ignore[no-untyped-def]
    svc, _provider, recorder, _ = service
    job = Job("x", [FnStep(lambda c: svc.cancel()), FnStep(lambda c: None)])
    finished = run_job(svc, recorder, job)
    assert finished.cancelled and not finished.ok


def test_device_loss(service) -> None:  # type: ignore[no-untyped-def]
    svc, provider, recorder, _ = service
    provider.board.lost = True
    recorder.wait(lambda: svc.state is DeviceState.NONE)
    provider.board.lost = False
    recorder.wait(lambda: svc.state is DeviceState.IDLE)


def test_busy_rejects_second_job(service) -> None:  # type: ignore[no-untyped-def]
    svc, _provider, recorder, _ = service
    gate = threading.Event()
    assert svc.submit(Job("a", [FnStep(lambda c: gate.wait(5))]))
    assert not svc.submit(Job("b", []))
    gate.set()
    recorder.wait(lambda: not svc.busy)


def resolver(name: str):  # type: ignore[no-untyped-def]
    return locate.find_tool(name, simulated=True)


def request(profile_id: str, operation: str, **kwargs):  # type: ignore[no-untyped-def]
    profile = PROFILES[profile_id]
    family = kwargs.pop("family", profile.families[0] if profile.families else None)
    return operations.OperationRequest(
        profile, family, profile.connectors[0], profile.engines[0], operation, **kwargs
    )


def test_stm32_program_on_simulated_openocd(service, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    svc, provider, recorder, records = service
    provider.board.set_input(pins.VREF_OK, True)
    image = tmp_path / "app.bin"
    image.write_bytes(b"\x01" * 1024)
    job = operations.build_job(
        request("stm32-swd", "program", file=image, address=0x08000000), resolver
    )
    finished = run_job(svc, recorder, job)
    assert finished.ok, finished.message
    progress = [e.fraction for e in recorder.of(JobProgress)]
    assert progress[-1] == pytest.approx(1.0)
    assert any(isinstance(e, LogLine) and "Verified OK" in e.text for e in recorder.events)
    assert records[-1]["result"] == "ok" and records[-1]["sha256"]
    assert records[-1]["operation"] == "program" and records[-1]["file"] == "app.bin"


def test_verify_failure_is_reported(service, tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    svc, provider, recorder, _ = service
    monkeypatch.setenv("UNIPROG_FAKE_SCENARIO", "verify-fail")
    provider.board.set_input(pins.VREF_OK, True)
    image = tmp_path / "app.hex"
    image.write_text(":00000001FF\n")
    job = operations.build_job(request("stm32-swd", "program", file=image), resolver)
    finished = run_job(svc, recorder, job)
    assert not finished.ok and "Weryfikacja" in finished.message


def test_fpga_flash_on_simulated_openfpgaloader(service, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    svc, provider, recorder, _ = service
    provider.board.set_input(pins.VREF_OK, True)
    bitstream = tmp_path / "top.fs"
    bitstream.write_bytes(b"\x00" * 64)
    job = operations.build_job(
        request("gowin-gw1n", "program-flash", file=bitstream, speed_khz=6000), resolver
    )
    finished = run_job(svc, recorder, job)
    assert finished.ok, finished.message


def test_tool_error_message(service, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    svc, provider, recorder, _ = service
    monkeypatch.setenv("UNIPROG_FAKE_SCENARIO", "error")
    provider.board.set_input(pins.VREF_OK, True)
    job = operations.build_job(request("stm32-swd", "identify"), resolver)
    finished = run_job(svc, recorder, job)
    assert not finished.ok and "OpenOCD" in finished.message


def test_missing_tool(service) -> None:  # type: ignore[no-untyped-def]
    svc, provider, recorder, _ = service
    provider.board.set_input(pins.VREF_OK, True)
    job = operations.build_job(request("stm32-swd", "reset"), lambda name: None)
    finished = run_job(svc, recorder, job)
    assert not finished.ok and "Nie znaleziono programu" in finished.message


def test_build_job_validation(tmp_path: Path) -> None:
    image = tmp_path / "a.bin"
    image.write_bytes(b"\0")
    with pytest.raises(UniprogError):
        operations.build_job(request("stm32-swd", "program"), resolver)  # no file
    with pytest.raises(UniprogError):
        operations.build_job(request("spi-nor", "read", file=image), resolver)  # M3 engine
    with pytest.raises(UniprogError):
        operations.build_job(request("stm32-swd", "load-sram", file=image), resolver)
    user = PROFILES["jtag-device"]
    req = operations.OperationRequest(
        user, user.families[0], "tc2030", "openocd", "read", file=image
    )
    with pytest.raises(UniprogError):
        operations.build_job(req, resolver)  # no target cfg
    identify = operations.OperationRequest(user, user.families[0], "tc2030", "openocd", "identify")
    assert operations.build_job(identify, resolver).title == "Identyfikacja"


def test_bin_without_address_fails_in_check_step(service, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    svc, provider, recorder, _ = service
    provider.board.set_input(pins.VREF_OK, True)
    image = tmp_path / "app.bin"
    image.write_bytes(b"\0")
    job = operations.build_job(request("stm32-swd", "program", file=image), resolver)
    finished = run_job(svc, recorder, job)
    assert not finished.ok and "adresu" in finished.message  # WF-21


def test_parse_address() -> None:
    assert operations.parse_address("") is None
    assert operations.parse_address("0x0800_0000") == 0x08000000
    with pytest.raises(UniprogError):
        operations.parse_address("zz")


def test_joblog_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "jobs.jsonl"
    joblog.append({"operation": "program", "result": "ok"}, path)
    entries = joblog.read(path)
    assert entries[0]["operation"] == "program" and "time" in entries[0]
