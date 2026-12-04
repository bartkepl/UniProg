"""Program settings in TOML (doc/app/dane.md, chapter 4).

Unknown keys are kept, so an older program version does not drop settings written by
a newer one.
"""

import logging
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import tomli_w

from uniprog.storage import paths

log = logging.getLogger(__name__)

RECENT_LIMIT = 10


@dataclass
class Settings:
    geometry: str = ""
    """Base64 of the main window geometry."""
    last_profile: str = ""
    last_family: str = ""
    last_connector: str = ""
    recent_presets: list[str] = field(default_factory=list)
    next_serial: int = 1
    check_updates_on_start: bool = True
    show_first_run: bool = True
    """Show the "Pierwsze uruchomienie" dialog at start (doc/app/interfejs.md, 5)."""
    log_level_file: str = "DEBUG"
    tool_paths: dict[str, str] = field(default_factory=dict)
    """User-selected tool executables by tool id (doc/app/narzedzia.md 6.3)."""
    programmers: dict[str, dict[str, str]] = field(default_factory=dict)
    """Per serial number: ``variant`` (auto/r59/base), ``detected``, ``detected_at`` (ADR 0016)."""
    raw: dict[str, Any] = field(default_factory=dict)

    def add_recent(self, preset_path: Path) -> None:
        """Move the preset to the top of the recent list (WF-72)."""
        text = str(preset_path)
        items = [p for p in self.recent_presets if Path(p) != Path(text)]
        self.recent_presets = [text, *items][:RECENT_LIMIT]

    def remove_recent(self, preset_path: Path) -> None:
        self.recent_presets = [p for p in self.recent_presets if Path(p) != preset_path]

    def programmer(self, serial: str) -> dict[str, str]:
        return self.programmers.setdefault(serial, {})


def _table(data: dict[str, Any], key: str) -> dict[str, Any]:
    value = data.get(key)
    return value if isinstance(value, dict) else {}


def _get(table: dict[str, Any], key: str, kind: type, default: Any) -> Any:
    value = table.get(key, default)
    return value if isinstance(value, kind) else default


def load(path: Path | None = None) -> Settings:
    path = path or paths.settings_file()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Settings()
    except (OSError, tomllib.TOMLDecodeError) as exc:
        log.warning("Settings not readable, using defaults: %s", exc)
        return Settings()
    ui = _table(data, "ui")
    presets = _table(data, "presets")
    eeprom = _table(data, "eeprom")
    updates = _table(data, "updates")
    log_table = _table(data, "log")
    recent = [p for p in _get(presets, "recent", list, []) if isinstance(p, str)]
    tools = {k: v for k, v in _table(data, "tools").items() if isinstance(v, str)}
    programmers = {
        serial: {k: v for k, v in entry.items() if isinstance(v, str)}
        for serial, entry in _table(data, "programmers").items()
        if isinstance(entry, dict)
    }
    return Settings(
        geometry=_get(ui, "geometry", str, ""),
        last_profile=_get(ui, "last_profile", str, ""),
        last_family=_get(ui, "last_family", str, ""),
        last_connector=_get(ui, "last_connector", str, ""),
        recent_presets=recent[:RECENT_LIMIT],
        next_serial=_get(eeprom, "next_serial", int, 1),
        check_updates_on_start=_get(updates, "check_on_start", bool, True),
        show_first_run=_get(ui, "show_first_run", bool, True),
        log_level_file=_get(log_table, "level_file", str, "DEBUG"),
        tool_paths=tools,
        programmers=programmers,
        raw=data,
    )


def save(settings: Settings, path: Path | None = None) -> None:
    path = path or paths.settings_file()
    data = dict(settings.raw)
    data["ui"] = {
        **_table(data, "ui"),
        "geometry": settings.geometry,
        "last_profile": settings.last_profile,
        "last_family": settings.last_family,
        "last_connector": settings.last_connector,
        "show_first_run": settings.show_first_run,
    }
    data["presets"] = {**_table(data, "presets"), "recent": settings.recent_presets}
    data["eeprom"] = {**_table(data, "eeprom"), "next_serial": settings.next_serial}
    data["updates"] = {
        **_table(data, "updates"),
        "check_on_start": settings.check_updates_on_start,
    }
    data["log"] = {**_table(data, "log"), "level_file": settings.log_level_file}
    data["tools"] = {**_table(data, "tools"), **settings.tool_paths}
    data["programmers"] = {
        serial: dict(entry) for serial, entry in settings.programmers.items() if entry
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(tomli_w.dumps(data), encoding="utf-8")
    tmp.replace(path)
    settings.raw = data
