"""targets/connectors.py against doc/uniprog.md chapter 2 (WF-12)."""

import pytest

from uniprog.targets.connectors import (
    CONNECTORS,
    SIGNALS,
    Interface,
    PinRole,
    signals,
)

from docs import SPEC, strip_code, table_after

TAG_TABLES = {
    "tc2030": "### 2.1 6-pin (TC2030), pinout z przetestowanej płytki ST-LINK V3",
    "tc2050": "### 2.2 10-pin (TC2050), układ sygnałów ARM Cortex Debug 10-pin",
}
COLUMNS = {Interface.SWD: 1, Interface.JTAG: 2, Interface.SPI: 3, Interface.UART: 4}


@pytest.mark.parametrize("connector_id", ["tc2030", "tc2050"])
def test_tag_connect_pinout_matches_spec(connector_id: str) -> None:
    rows = table_after(SPEC, TAG_TABLES[connector_id])
    connector = CONNECTORS[connector_id]
    assert len(rows) == len(connector.nets)
    for row in rows:
        pin = int(row[0])
        assert connector.nets[pin] == strip_code(row[5]), pin
        for interface, column in COLUMNS.items():
            assert SIGNALS[interface][connector_id][pin].name == row[column], (interface, pin)


def test_i2c_pinout_matches_spec() -> None:
    rows = table_after(SPEC, "### 2.4 Port I2C (J4), pinout pamięci 24Cxx w SOIC-8")
    connector = CONNECTORS["soic8"]
    for pin_text, signal, net, _ in rows:
        pin = int(pin_text)
        assert connector.nets[pin] == strip_code(net)
        assert SIGNALS[Interface.I2C]["soic8"][pin].name == signal


@pytest.mark.parametrize("connector_id", list(CONNECTORS))
def test_layouts_cover_every_pin_once(connector_id: str) -> None:
    connector = CONNECTORS[connector_id]
    pins = set(connector.nets)
    assert set(connector.header.positions) == pins
    assert set(connector.footprint.positions) == pins
    assert len(set(connector.footprint.positions.values())) == len(pins)


def test_tag_connect_footprint_rows() -> None:
    """Top row 2-4-6 / 10..6, bottom row 1-3-5 / 1..5 (Tag-Connect drawings)."""
    for connector_id, top, bottom in (
        ("tc2030", [2, 4, 6], [1, 3, 5]),
        ("tc2050", [10, 9, 8, 7, 6], [1, 2, 3, 4, 5]),
    ):
        positions = CONNECTORS[connector_id].footprint.positions
        assert sorted(top, key=lambda p: positions[p][0]) == top
        assert sorted(bottom, key=lambda p: positions[p][0]) == bottom
        assert all(positions[p][1] < positions[q][1] for p in top for q in bottom)
        assert positions[1][0] == positions[top[0]][0]  # pin 1 opposite the first top pin


def test_every_interface_has_all_pins() -> None:
    for interface, by_connector in SIGNALS.items():
        for connector_id, pin_signals in by_connector.items():
            connector = CONNECTORS[connector_id]
            assert interface in connector.interfaces
            assert set(pin_signals) == set(connector.nets)


def test_ground_and_vref_roles_follow_nets() -> None:
    for by_connector in SIGNALS.values():
        for connector_id, pin_signals in by_connector.items():
            nets = CONNECTORS[connector_id].nets
            for pin, signal in pin_signals.items():
                assert (nets[pin] == "GND") == (signal.role is PinRole.GND)


def test_labels_override_name_and_promote_unused_pin() -> None:
    result = signals("tc2050", Interface.SWD, {7: "BOOT0", 8: "X"})
    assert result[7].name == "BOOT0" and result[7].role is PinRole.AUX
    assert result[8].role is PinRole.AUX
    assert result[2].name == "SWDIO"
