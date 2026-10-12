"""Settings and project presets (WF-70 - WF-73)."""

from pathlib import Path

import pytest

from uniprog.errors import ProfileError
from uniprog.storage import paths, presets, settings
from uniprog.targets.model import Preset


def test_app_dir_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNIPROG_HOME", str(tmp_path))
    assert paths.settings_file() == tmp_path / "settings.toml"


def test_settings_round_trip_keeps_unknown_keys(tmp_path: Path) -> None:
    path = tmp_path / "settings.toml"
    path.write_text('future = 1\n[ui]\nlast_profile = "a"\ntheme = "dark"\n', encoding="utf-8")
    s = settings.load(path)
    assert s.last_profile == "a"
    s.last_connector = "tc2050"
    settings.save(s, path)
    again = settings.load(path)
    assert again.last_connector == "tc2050"
    assert again.raw["future"] == 1 and again.raw["ui"]["theme"] == "dark"


def test_settings_missing_or_broken_file(tmp_path: Path) -> None:
    assert settings.load(tmp_path / "none.toml").last_profile == ""
    broken = tmp_path / "broken.toml"
    broken.write_text("[[[", encoding="utf-8")
    assert settings.load(broken).recent_presets == []


def test_recent_presets_limit_and_order() -> None:
    s = settings.Settings()
    for i in range(12):
        s.add_recent(Path(f"p{i}.uniprog.toml"))
    s.add_recent(Path("p5.uniprog.toml"))
    assert len(s.recent_presets) == settings.RECENT_LIMIT
    assert s.recent_presets[0] == "p5.uniprog.toml"
    assert s.recent_presets.count("p5.uniprog.toml") == 1


def _preset(tmp_path: Path) -> Preset:
    preset = Preset(
        name="SFP — FPGA",
        profile="gowin-gw1n",
        family="gw1n-9c",
        connector="tc2050",
        engine="openfpgaloader",
        options={"speed_khz": 6000, "verify": True},
        sequence=[{"operation": "program-flash", "file": "bitstream"}],
        extra={"comment": "kept"},
    )
    preset.path = tmp_path / "proj" / "fpga.uniprog.toml"
    return preset


def test_preset_round_trip(tmp_path: Path) -> None:
    preset = _preset(tmp_path)
    bitstream = tmp_path / "proj" / "impl" / "top.fs"
    presets.set_file(preset, "bitstream", bitstream)
    assert preset.files["bitstream"] == "impl/top.fs"
    presets.save(preset, preset.path)  # type: ignore[arg-type]
    loaded = presets.load(tmp_path / "proj" / "fpga.uniprog.toml")
    assert loaded.name == "SFP — FPGA" and loaded.options["speed_khz"] == 6000
    assert loaded.sequence == [{"operation": "program-flash", "file": "bitstream"}]
    assert loaded.extra == {"comment": "kept"}
    assert presets.resolve_file(loaded, "bitstream") == bitstream.resolve()


def test_preset_moved_with_project_still_resolves(tmp_path: Path) -> None:
    """WF-71: the preset works after the whole project directory is moved."""
    preset = _preset(tmp_path)
    presets.set_file(preset, "bitstream", tmp_path / "proj" / "impl" / "top.fs")
    presets.save(preset, preset.path)  # type: ignore[arg-type]
    moved = tmp_path / "elsewhere"
    (tmp_path / "proj").rename(moved)
    loaded = presets.load(moved / "fpga.uniprog.toml")
    assert presets.resolve_file(loaded, "bitstream") == (moved / "impl" / "top.fs").resolve()


def test_save_as_other_directory_rebases_paths(tmp_path: Path) -> None:
    preset = _preset(tmp_path)
    target = tmp_path / "proj" / "impl" / "top.fs"
    presets.set_file(preset, "bitstream", target)
    presets.save(preset, tmp_path / "other" / "copy.uniprog.toml")
    loaded = presets.load(tmp_path / "other" / "copy.uniprog.toml")
    assert presets.resolve_file(loaded, "bitstream") == target.resolve()


def test_invalid_preset(tmp_path: Path) -> None:
    path = tmp_path / "bad.uniprog.toml"
    path.write_text("files = { a = 1 }\n", encoding="utf-8")
    with pytest.raises(ProfileError):
        presets.load(path)
    with pytest.raises(ProfileError):
        presets.load(tmp_path / "missing.uniprog.toml")
