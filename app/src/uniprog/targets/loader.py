"""Loading and validation of target profiles (doc/app/dane.md, 2.3)."""

import logging
import tomllib
from collections.abc import Iterable
from importlib import resources
from pathlib import Path
from typing import Any

from uniprog.core.uart_entry import SEQUENCES
from uniprog.errors import ProfileError
from uniprog.targets.connectors import CONNECTORS, Interface
from uniprog.targets.model import ENGINES, INTERFACE_ENGINES, OPERATIONS, Family, Profile

log = logging.getLogger(__name__)

SCHEMA_VERSION = 1

_PROFILE_KEYS = {
    "schema",
    "id",
    "name",
    "category",
    "interface",
    "connectors",
    "engines",
    "operations",
    "notes",
    "warnings",
    "labels",
    "host_reset",
    "aux",
    "speed",
    "uart",
    "family",
    "order",
}

AUX_ROLES = ("", "boot0", "jtagsel")
UART_FORMATS = ("8N1", "8E1", "8E2", "8O1")
"""Roles of the AUX line a profile can declare (WF-22)."""


def _require(data: dict[str, Any], key: str, kind: type, source: str) -> Any:
    if key not in data:
        raise ProfileError(f"Brak pola „{key}”.", source)
    value = data[key]
    if not isinstance(value, kind):
        raise ProfileError(f"Pole „{key}” ma zły typ.", source)
    return value


def _str_list(data: dict[str, Any], key: str, source: str, required: bool) -> tuple[str, ...]:
    if key not in data and not required:
        return ()
    value = _require(data, key, list, source)
    if not all(isinstance(item, str) for item in value):
        raise ProfileError(f"Pole „{key}” musi być listą tekstów.", source)
    return tuple(value)


def parse_profile(data: dict[str, Any], source: str = "") -> Profile:
    """Build a profile from TOML data; raises ProfileError with a Polish message."""
    schema = _require(data, "schema", int, source)
    if schema > SCHEMA_VERSION:
        raise ProfileError(f"Nieobsługiwana wersja formatu profilu: {schema}.", source)
    unknown = set(data) - _PROFILE_KEYS
    if unknown:
        raise ProfileError(f"Nieznane pola: {', '.join(sorted(unknown))}.", source)

    profile_id = _require(data, "id", str, source)
    name = _require(data, "name", str, source)
    category = _require(data, "category", str, source)
    try:
        interface = Interface(_require(data, "interface", str, source))
    except ValueError:
        raise ProfileError(f"Nieznany interfejs: {data['interface']}.", source) from None

    connectors = _str_list(data, "connectors", source, required=True)
    if not connectors:
        raise ProfileError("Lista złączy jest pusta.", source)
    for connector_id in connectors:
        connector = CONNECTORS.get(connector_id)
        if connector is None:
            raise ProfileError(f"Nieznane złącze: {connector_id}.", source)
        if interface not in connector.interfaces:
            raise ProfileError(
                f"Złącze {connector_id} nie obsługuje interfejsu {interface}.", source
            )

    engines = _str_list(data, "engines", source, required=True)
    if not engines:
        raise ProfileError("Lista silników jest pusta.", source)
    for engine in engines:
        if engine not in ENGINES:
            raise ProfileError(f"Nieznany silnik: {engine}.", source)
        if engine not in INTERFACE_ENGINES[interface]:
            raise ProfileError(f"Silnik {engine} nie obsługuje interfejsu {interface}.", source)

    operations = _str_list(data, "operations", source, required=True)
    for operation in operations:
        if operation not in OPERATIONS:
            raise ProfileError(f"Nieznana operacja: {operation}.", source)

    labels: dict[str, str] = {}
    for key, value in data.get("labels", {}).items():
        connector_id, _, pin_text = key.partition(".")
        if connector_id not in connectors or not pin_text.isdigit():
            raise ProfileError(f"Etykieta „{key}” wskazuje złącze spoza profilu.", source)
        if int(pin_text) not in CONNECTORS[connector_id].nets:
            raise ProfileError(f"Etykieta „{key}” wskazuje nieistniejący pin.", source)
        if not isinstance(value, str):
            raise ProfileError(f"Etykieta „{key}” musi być tekstem.", source)
        labels[key] = value

    speed = data.get("speed", {})
    if not isinstance(speed, dict):
        raise ProfileError("Pole „speed” musi być tabelą.", source)
    speed_default = speed.get("default")
    speed_max = speed.get("max")
    for value in (speed_default, speed_max):
        if value is not None and (not isinstance(value, int) or value <= 0):
            raise ProfileError("Prędkość musi być dodatnią liczbą całkowitą (kHz).", source)

    order = data.get("order", 100)
    if not isinstance(order, int):
        raise ProfileError("Pole „order” musi być liczbą całkowitą.", source)

    host_reset = data.get("host_reset", False)
    if not isinstance(host_reset, bool):
        raise ProfileError("Pole „host_reset” musi być wartością logiczną.", source)

    aux = data.get("aux", "")
    if aux not in AUX_ROLES:
        raise ProfileError("Pole „aux” przyjmuje wartość „boot0” albo „jtagsel”.", source)

    uart = data.get("uart", {})
    if not isinstance(uart, dict) or set(uart) - {"baud", "format", "entry"}:
        raise ProfileError("Tabela „uart” przyjmuje pola baud, format, entry.", source)
    baud = uart.get("baud", 115_200)
    if not isinstance(baud, int) or baud <= 0:
        raise ProfileError("Prędkość UART musi być dodatnią liczbą całkowitą.", source)
    line = uart.get("format", "8N1")
    if line not in UART_FORMATS:
        raise ProfileError(f"Format UART: {', '.join(UART_FORMATS)}.", source)
    entry_name = uart.get("entry", "")
    if entry_name and entry_name not in SEQUENCES:
        raise ProfileError(f"Nieznana sekwencja wejścia: {entry_name}.", source)
    if uart and interface is not Interface.UART:
        raise ProfileError("Tabela „uart” dotyczy profili z interfejsem uart.", source)

    families: list[Family] = []
    for entry in data.get("family", []):
        if not isinstance(entry, dict):
            raise ProfileError("Wpis [[family]] musi być tabelą.", source)
        family_id = _require(entry, "id", str, source)
        family_name = _require(entry, "name", str, source)
        if any(f.id == family_id for f in families):
            raise ProfileError(f"Powtórzony identyfikator rodziny: {family_id}.", source)
        params = {k: v for k, v in entry.items() if k not in ("id", "name")}
        families.append(Family(family_id, family_name, params))

    return Profile(
        id=profile_id,
        name=name,
        category=category,
        interface=interface,
        connectors=connectors,
        engines=engines,
        operations=operations,
        notes=_str_list(data, "notes", source, required=False),
        warnings=_str_list(data, "warnings", source, required=False),
        labels=labels,
        host_reset=host_reset,
        aux=aux,
        speed_default=speed_default,
        speed_max=speed_max,
        baud=baud,
        line=line,
        entry=entry_name,
        families=tuple(families),
        order=order,
        source=source,
    )


def load_profile_text(text: str, source: str = "") -> Profile:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ProfileError("Błąd składni pliku TOML.", f"{source}: {exc}") from exc
    return parse_profile(data, source)


def load_profiles(
    items: Iterable[tuple[str, str]],
) -> tuple[list[Profile], list[ProfileError]]:
    """Load (source, text) pairs; invalid or duplicate profiles are skipped and reported."""
    profiles: list[Profile] = []
    errors: list[ProfileError] = []
    seen: set[str] = set()
    for source, text in items:
        try:
            profile = load_profile_text(text, source)
            if profile.id in seen:
                raise ProfileError(f"Powtórzony identyfikator profilu: {profile.id}.", source)
        except ProfileError as exc:
            log.warning("Profile skipped: %s (%s)", exc.message, exc.details)
            errors.append(exc)
            continue
        seen.add(profile.id)
        profiles.append(profile)
    return profiles, errors


def builtin_sources() -> list[tuple[str, str]]:
    folder = resources.files("uniprog.targets") / "profiles"
    return sorted(
        (entry.name, entry.read_text(encoding="utf-8"))
        for entry in folder.iterdir()
        if entry.name.endswith(".toml")
    )


def directory_sources(path: Path) -> list[tuple[str, str]]:
    if not path.is_dir():
        return []
    return [(str(p), p.read_text(encoding="utf-8")) for p in sorted(path.glob("*.toml"))]


def load_builtin() -> tuple[list[Profile], list[ProfileError]]:
    return load_profiles(builtin_sources())


def load_all(user_dir: Path | None) -> tuple[list[Profile], list[ProfileError]]:
    """Built-in profiles plus user profiles; a user profile replaces a built-in one by id."""
    profiles, errors = load_builtin()
    if user_dir is None:
        return profiles, errors
    user, user_errors = load_profiles(directory_sources(user_dir))
    replaced = {p.id for p in user}
    merged = [p for p in profiles if p.id not in replaced] + user
    return merged, errors + user_errors
