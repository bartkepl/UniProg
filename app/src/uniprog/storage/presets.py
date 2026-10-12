"""Project presets ``*.uniprog.toml`` (doc/app/dane.md, chapter 3; WF-70, WF-71).

File paths are stored relative to the preset directory, so a preset kept in the
repository of a board project works after the project is moved or cloned.
"""

import os
import tomllib
from pathlib import Path
from typing import Any

import tomli_w

from uniprog.errors import ProfileError
from uniprog.targets.model import Preset

SCHEMA_VERSION = 1
SUFFIX = ".uniprog.toml"

_KNOWN = {
    "schema",
    "name",
    "profile",
    "family",
    "connector",
    "engine",
    "programmer_serial",
    "files",
    "options",
    "sequence",
}


def _str(data: dict[str, Any], key: str, source: str) -> str:
    value = data.get(key, "")
    if not isinstance(value, str):
        raise ProfileError(f"Pole „{key}” presetu musi być tekstem.", source)
    return value


def parse(data: dict[str, Any], path: Path | None = None) -> Preset:
    source = str(path or "")
    schema = data.get("schema", SCHEMA_VERSION)
    if not isinstance(schema, int) or schema > SCHEMA_VERSION:
        raise ProfileError(f"Nieobsługiwana wersja formatu presetu: {schema}.", source)
    files = data.get("files", {})
    options = data.get("options", {})
    sequence = data.get("sequence", [])
    if not isinstance(files, dict) or not all(isinstance(v, str) for v in files.values()):
        raise ProfileError("Tabela [files] musi zawierać ścieżki tekstowe.", source)
    if not isinstance(options, dict):
        raise ProfileError("[options] musi być tabelą.", source)
    if not isinstance(sequence, list) or not all(isinstance(s, dict) for s in sequence):
        raise ProfileError("[[sequence]] musi być listą tabel.", source)
    return Preset(
        name=_str(data, "name", source),
        profile=_str(data, "profile", source),
        family=_str(data, "family", source),
        connector=_str(data, "connector", source),
        engine=_str(data, "engine", source),
        programmer_serial=_str(data, "programmer_serial", source),
        files=dict(files),
        options=dict(options),
        sequence=[dict(s) for s in sequence],
        extra={k: v for k, v in data.items() if k not in _KNOWN},
        path=path,
    )


def load(path: Path) -> Preset:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ProfileError("Nie można odczytać pliku presetu.", f"{path}: {exc}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ProfileError("Błąd składni pliku presetu.", f"{path}: {exc}") from exc
    return parse(data, path)


def to_dict(preset: Preset) -> dict[str, Any]:
    data: dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "name": preset.name,
        "profile": preset.profile,
        "family": preset.family,
        "connector": preset.connector,
        "engine": preset.engine,
        "programmer_serial": preset.programmer_serial,
    }
    data.update(preset.extra)
    data["files"] = dict(preset.files)
    data["options"] = dict(preset.options)
    if preset.sequence:
        data["sequence"] = [dict(s) for s in preset.sequence]
    return data


def save(preset: Preset, path: Path) -> None:
    """Write the preset; paths already relative stay valid for the new location."""
    if preset.path is not None and preset.path.parent.resolve() != path.parent.resolve():
        absolute = {key: resolve_file(preset, key) for key in preset.files}
        preset.path = path
        for key, file_path in absolute.items():
            set_file(preset, key, file_path)
    preset.path = path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(tomli_w.dumps(to_dict(preset)), encoding="utf-8")


def resolve_file(preset: Preset, key: str) -> Path:
    """Absolute path of a preset file entry (relative to the preset directory)."""
    stored = Path(preset.files[key])
    if stored.is_absolute() or preset.path is None:
        return stored
    return (preset.path.parent / stored).resolve()


def set_file(preset: Preset, key: str, file_path: Path) -> None:
    """Store a file path relative to the preset directory when possible (WF-71)."""
    if preset.path is None:
        preset.files[key] = str(file_path)
        return
    base = preset.path.parent.resolve()
    target = file_path.resolve()
    try:
        relative = os.path.relpath(target, base)
    except ValueError:  # different drive on Windows
        preset.files[key] = str(target)
        return
    preset.files[key] = Path(relative).as_posix()
