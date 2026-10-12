"""Memory jobs end to end on the simulated programmer (WF-40 - WF-42, WF-50 - WF-52, WN-04)."""

from pathlib import Path

import pytest

from uniprog.core import operations
from uniprog.core.device import DeviceService
from uniprog.core.events import DeviceState
from uniprog.hw import pins
from uniprog.hw.sim import SimProvider
from uniprog.hw.sim_memories import Sim24Cxx, SimSpiNor
from uniprog.memories import hexfile
from uniprog.targets import loader

from test_device import Recorder, run_job

PROFILES = {p.id: p for p in loader.load_builtin()[0]}


@pytest.fixture
def setup():  # type: ignore[no-untyped-def]
    provider = SimProvider(demo_memories=False)
    board = provider.board
    board.i2c_devices.append(Sim24Cxx(4096, 32, 2, 0, write_cycle_s=0.001))
    board.spi_device = SimSpiNor(busy_s=0.0001)
    recorder = Recorder()
    svc = DeviceService(provider, recorder, poll_interval_s=0.02)
    svc.start()
    recorder.wait(lambda: svc.state is DeviceState.IDLE)
    yield svc, board, recorder
    svc.stop()


def i2c_request(operation: str, **kwargs):  # type: ignore[no-untyped-def]
    profile = PROFILES["i2c-24cxx"]
    return operations.OperationRequest(
        profile, profile.family("24c32"), "soic8", "i2c-builtin", operation, **kwargs
    )


def spi_request(operation: str, connector: str = "tc2030", **kwargs):  # type: ignore[no-untyped-def]
    profile = PROFILES["spi-nor"]
    return operations.OperationRequest(profile, None, connector, "spi-builtin", operation, **kwargs)


def build(request):  # type: ignore[no-untyped-def]
    return operations.build_job(request, lambda name: None)


def test_i2c_program_verify_read(setup, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    svc, board, recorder = setup
    data = bytes((i * 13) & 0xFF for i in range(1000))
    image = tmp_path / "eeprom.bin"
    image.write_bytes(data)
    assert run_job(svc, recorder, build(i2c_request("program", file=image))).ok
    assert bytes(board.i2c_devices[0].data[:1000]) == data
    out = tmp_path / "dump.hex"
    finished = run_job(svc, recorder, build(i2c_request("read", file=out)))
    assert finished.ok
    assert hexfile.load(out).data[:1000] == data
    assert svc.last_result is not None and svc.last_result.results["data"][:1000] == data
    assert board.lines.value & pins.CONTROL_OUT == pins.DEFAULT  # WN-04
    assert not board.lines.value & (pins.I2C_PWR_EN | pins.I2C_WP_LO | pins.I2C_EN)


def test_i2c_refused_with_vref(setup) -> None:  # type: ignore[no-untyped-def]
    svc, board, recorder = setup
    board.set_input(pins.VREF_OK, True)
    finished = run_job(svc, recorder, build(i2c_request("scan")))
    assert not finished.ok and "Tag-Connect" in finished.message  # BL-2


def test_i2c_scan(setup) -> None:  # type: ignore[no-untyped-def]
    svc, _, recorder = setup
    assert run_job(svc, recorder, build(i2c_request("scan"))).ok
    assert svc.last_result is not None and svc.last_result.results["scan"] == [0x50]


def test_i2c_short_circuit_reported(setup) -> None:  # type: ignore[no-untyped-def]
    svc, board, recorder = setup
    board.i2c_short = True
    finished = run_job(svc, recorder, build(i2c_request("read")))
    assert not finished.ok and "zwarcie" in finished.message
    assert not board.lines.value & pins.I2C_PWR_EN


def test_spi_program_with_host_reset(setup, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    svc, board, recorder = setup
    board.set_input(pins.VREF_OK, True)
    data = bytes((i * 7) & 0xFF for i in range(10000))
    image = tmp_path / "flash.bin"
    image.write_bytes(data)
    request = spi_request("program", connector="tc2050", file=image, host_reset=True)
    board.lines.history.clear()
    finished = run_job(svc, recorder, build(request))
    assert finished.ok, finished.message
    assert board.spi_device is not None and bytes(board.spi_device.data[:10000]) == data
    assert any(value & pins.RST10_DIR for value, _ in board.lines.history)  # WF-42
    assert board.lines.value & pins.CONTROL_OUT == pins.DEFAULT


def test_spi_requires_vref(setup) -> None:  # type: ignore[no-untyped-def]
    svc, _, recorder = setup
    finished = run_job(svc, recorder, build(spi_request("identify")))
    assert not finished.ok and "VREF" in finished.message  # BL-1


def test_spi_protected_flash_needs_unprotect(setup, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    svc, board, recorder = setup
    board.set_input(pins.VREF_OK, True)
    board.spi_device = SimSpiNor(protected=True, busy_s=0)
    image = tmp_path / "a.bin"
    image.write_bytes(b"\x00" * 64)
    finished = run_job(svc, recorder, build(spi_request("program", file=image)))
    assert not finished.ok and "Zdejmij ochronę" in finished.message
    assert run_job(svc, recorder, build(spi_request("unprotect"))).ok
    assert run_job(svc, recorder, build(spi_request("program", file=image))).ok


def test_host_reset_only_on_tc2050() -> None:
    with pytest.raises(Exception, match="TC2050"):
        build(spi_request("read", connector="tc2030", host_reset=True))
