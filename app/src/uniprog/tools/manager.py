"""Tool manager: releases, download, SHA-256, installation (doc/app/narzedzia.md 6, WF-90).

Layout::

    %LocalAppData%\\Uniprog\\tools\\
    ├── openocd\\0.12.0-7\\bin\\openocd.exe
    ├── openfpgaloader\\1.1.1\\openFPGALoader.exe
    └── tools.toml          active versions

Network access goes through ``Http`` so tests run offline.
"""

import hashlib
import json
import re
import shutil
import tempfile
import tomllib
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import tomli_w

from uniprog.errors import CancelledError, ToolError
from uniprog.storage import paths
from uniprog.tools import locate

USER_AGENT = "Uniprog-tool-manager"
API = "https://api.github.com/repos/{repo}/releases"


class Http(Protocol):
    def get(self, url: str) -> bytes: ...

    def download(
        self,
        url: str,
        target: Path,
        progress: Callable[[int, int], None],
        cancelled: Callable[[], bool],
    ) -> None: ...


class UrllibHttp:
    def _request(self, url: str) -> urllib.request.Request:
        return urllib.request.Request(url, headers={"User-Agent": USER_AGENT})

    def get(self, url: str) -> bytes:
        with urllib.request.urlopen(self._request(url), timeout=30) as response:
            data: bytes = response.read()
            return data

    def download(
        self,
        url: str,
        target: Path,
        progress: Callable[[int, int], None],
        cancelled: Callable[[], bool],
    ) -> None:
        with urllib.request.urlopen(self._request(url), timeout=60) as response:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            with target.open("wb") as handle:
                while block := response.read(1 << 16):
                    if cancelled():
                        raise CancelledError()
                    handle.write(block)
                    done += len(block)
                    progress(done, total)


@dataclass(frozen=True)
class Source:
    repo: str
    asset: str
    """Regex of the archive name; group 1 = version."""
    checksum_suffix: str
    """Checksum file next to the archive; empty: the SHA-256 ``digest`` the GitHub API
    reports for the asset."""
    tag_prefix: str = ""
    """Only releases whose tag starts with the prefix (own repository)."""


SOURCES: dict[str, Source] = {
    "openocd": Source(
        "xpack-dev-tools/openocd-xpack", r"xpack-openocd-([\d.]+-\d+)-win32-x64\.zip$", ".sha"
    ),
    "openfpgaloader": Source(
        "bartkepl/UniProg",
        r"openFPGALoader-win64\.zip$",
        ".sha256",
        tag_prefix="tools-openfpgaloader-v",
    ),
    "flashrom": Source(
        "bartkepl/UniProg",
        r"flashrom-win64\.zip$",
        ".sha256",
        tag_prefix="tools-flashrom-v",
    ),
    "esptool": Source(
        "espressif/esptool", r"esptool-v([\d.]+)-windows-amd64\.zip$", checksum_suffix=""
    ),
}


@dataclass(frozen=True)
class Release:
    tool: str
    version: str
    url: str
    checksum_url: str
    name: str
    sha256: str = ""
    """Expected SHA-256 from the API (sources without a checksum file)."""


@dataclass(frozen=True)
class Installed:
    tool: str
    version: str
    executable: Path
    active: bool


def registry_file() -> Path:
    return paths.tools_dir() / "tools.toml"


def _read_registry() -> dict[str, str]:
    try:
        data = tomllib.loads(registry_file().read_text(encoding="utf-8"))
    except (FileNotFoundError, tomllib.TOMLDecodeError):
        return {}
    active = data.get("active", {})
    return (
        {k: v for k, v in active.items() if isinstance(v, str)} if isinstance(active, dict) else {}
    )


def _write_registry(active: dict[str, str]) -> None:
    path = registry_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(tomli_w.dumps({"active": active}), encoding="utf-8")


def tool_dir(tool: str) -> Path:
    return paths.tools_dir() / tool


def installed(tool: str) -> list[Installed]:
    spec = locate.TOOLS[tool]
    active = _read_registry().get(tool, "")
    result = []
    root = tool_dir(tool)
    if root.is_dir():
        for folder in sorted(p for p in root.iterdir() if p.is_dir()):
            executable = next(iter(folder.rglob(spec.executable)), None)
            if executable is not None:
                result.append(Installed(tool, folder.name, executable, folder.name == active))
    return result


def active_executable(tool: str) -> Path | None:
    return next((i.executable for i in installed(tool) if i.active), None)


def latest_release(tool: str, http: Http) -> Release | None:
    source = SOURCES[tool]
    url = API.format(repo=source.repo) + ("" if source.tag_prefix else "/latest")
    try:
        payload = json.loads(http.get(url))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:  # private repository or nothing published yet
            return None
        raise ToolError("Nie udało się pobrać listy wydań z GitHub.", str(exc)) from exc
    except Exception as exc:
        raise ToolError("Nie udało się pobrać listy wydań z GitHub.", str(exc)) from exc
    releases = payload if isinstance(payload, list) else [payload]
    for release in releases:
        tag = str(release.get("tag_name", ""))
        if source.tag_prefix and not tag.startswith(source.tag_prefix):
            continue
        if release.get("draft") or release.get("prerelease"):
            continue
        listed = release.get("assets", [])
        assets = {a["name"]: a["browser_download_url"] for a in listed}
        digests = {a["name"]: str(a.get("digest") or "") for a in listed}
        for name, asset_url in assets.items():
            match = re.search(source.asset, name)
            if not match:
                continue
            version = match.group(1) if match.groups() else tag.removeprefix(source.tag_prefix)
            if not source.checksum_suffix:
                digest = digests.get(name, "")
                if not digest.startswith("sha256:"):
                    continue
                return Release(tool, version, asset_url, "", name, digest.removeprefix("sha256:"))
            checksum = assets.get(name + source.checksum_suffix)
            if checksum is None:
                continue
            return Release(tool, version, asset_url, checksum, name)
    return None


def _expected_sha(text: str, name: str) -> str:
    for line in text.splitlines():
        parts = line.split()
        is_hash = bool(parts) and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]) is not None
        if is_hash and (len(parts) == 1 or parts[-1].lstrip("*") == name):
            return parts[0].lower()
    raise ToolError("Plik sumy kontrolnej ma nieznany format.", text[:200])


def _extract(archive: Path, target: Path) -> None:
    """Extract, dropping a single top-level folder (xpack archives)."""
    with zipfile.ZipFile(archive) as zf:
        names = [n for n in zf.namelist() if n and not n.endswith("/")]
        roots = {n.split("/", 1)[0] for n in names}
        strip = len(roots) == 1 and all("/" in n for n in names)
        for info in zf.infolist():
            if info.is_dir():
                continue
            relative = info.filename.split("/", 1)[1] if strip else info.filename
            destination = (target / relative).resolve()
            if not destination.is_relative_to(target.resolve()):
                raise ToolError("Archiwum zawiera niedozwolone ścieżki.", info.filename)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, destination.open("wb") as dst:
                shutil.copyfileobj(src, dst)


def install(
    release: Release,
    http: Http,
    progress: Callable[[float, str], None] = lambda f, t: None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Installed:
    """Download, verify SHA-256, extract, test run, activate (narzedzia.md 6.2)."""
    spec = locate.TOOLS[release.tool]
    work = Path(tempfile.mkdtemp(prefix="uniprog-tool-"))
    try:
        archive = work / release.name
        progress(0.0, "Pobieranie")
        http.download(
            release.url,
            archive,
            lambda done, total: progress(0.9 * done / total if total else 0.0, "Pobieranie"),
            cancelled,
        )
        expected = release.sha256.lower() or _expected_sha(
            http.get(release.checksum_url).decode("ascii", "replace"), release.name
        )
        actual = hashlib.sha256(archive.read_bytes()).hexdigest()
        if actual != expected:
            raise ToolError(
                f"Suma SHA-256 pliku {release.name} się nie zgadza — instalacja przerwana.",
                f"expected {expected}, got {actual}",
            )
        progress(0.92, "Rozpakowanie")
        target = tool_dir(release.tool) / release.version
        if target.exists():
            shutil.rmtree(target)
        staging = work / "extract"
        _extract(archive, staging)
        executable = next(iter(staging.rglob(spec.executable)), None)
        if executable is None:
            raise ToolError(f"Archiwum nie zawiera pliku {spec.executable}.")
        progress(0.96, "Test uruchomienia")
        version = locate.probe_version(spec, (str(executable),))
        if version is None:
            raise ToolError(f"{spec.title}: nowa wersja nie uruchamia się poprawnie.")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(staging), str(target))
        active = _read_registry()
        active[release.tool] = release.version
        _write_registry(active)
        progress(1.0, "Zainstalowano")
        return next(i for i in installed(release.tool) if i.version == release.version)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def activate(tool: str, version: str) -> None:
    if not any(i.version == version for i in installed(tool)):
        raise ToolError(f"Wersja {version} nie jest zainstalowana.")
    active = _read_registry()
    active[tool] = version
    _write_registry(active)


def remove_inactive(tool: str) -> list[str]:
    """Remove all versions except the active one; returns the removed versions."""
    removed = []
    for item in installed(tool):
        if not item.active:
            shutil.rmtree(tool_dir(tool) / item.version, ignore_errors=True)
            removed.append(item.version)
    return removed
