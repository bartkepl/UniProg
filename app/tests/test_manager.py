"""Tool manager, licences and updates (WF-90, WF-92, WF-93, WN-07)."""

import hashlib
import io
import json
import urllib.error
import zipfile
from collections.abc import Callable
from email.message import Message
from pathlib import Path

import pytest

from uniprog import licenses
from uniprog.errors import ToolError
from uniprog.tools import locate, manager
from uniprog.update import velopack as updater


def make_zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buffer.getvalue()


class FakeHttp:
    def __init__(self, routes: dict[str, bytes]) -> None:
        self.routes = routes

    def get(self, url: str) -> bytes:
        if url not in self.routes:
            raise OSError(f"404 {url}")
        return self.routes[url]

    def download(
        self,
        url: str,
        target: Path,
        progress: Callable[[int, int], None],
        cancelled: Callable[[], bool],
    ) -> None:
        data = self.get(url)
        target.write_bytes(data)
        progress(len(data), len(data))


OPENOCD_ZIP = make_zip(
    {
        "xpack-openocd-0.12.0-7/bin/openocd.exe": b"exe",
        "xpack-openocd-0.12.0-7/share/openocd/scripts/target/stm32f4x.cfg": b"cfg",
    }
)
OPENOCD_NAME = "xpack-openocd-0.12.0-7-win32-x64.zip"
BASE = "https://example/dl/"


def openocd_http(archive: bytes = OPENOCD_ZIP, sha: str | None = None) -> FakeHttp:
    digest = sha or hashlib.sha256(archive).hexdigest()
    release = {
        "tag_name": "v0.12.0-7",
        "assets": [
            {"name": OPENOCD_NAME, "browser_download_url": BASE + OPENOCD_NAME},
            {"name": OPENOCD_NAME + ".sha", "browser_download_url": BASE + "sha"},
            {"name": "xpack-openocd-0.12.0-7-linux-x64.tar.gz", "browser_download_url": BASE + "x"},
        ],
    }
    own = [
        {"tag_name": "app-v1.0.0", "assets": []},
        {
            "tag_name": "tools-openfpgaloader-v1.1.1",
            "assets": [
                {"name": "openFPGALoader-win64.zip", "browser_download_url": BASE + "ofl"},
                {
                    "name": "openFPGALoader-win64.zip.sha256",
                    "browser_download_url": BASE + "ofl.sha",
                },
            ],
        },
    ]
    xpack = "https://api.github.com/repos/xpack-dev-tools/openocd-xpack/releases/latest"
    return FakeHttp(
        {
            xpack: json.dumps(release).encode(),
            "https://api.github.com/repos/bartkepl/UniProg/releases": json.dumps(own).encode(),
            BASE + OPENOCD_NAME: archive,
            BASE + "sha": f"{digest}  {OPENOCD_NAME}\n".encode(),
        }
    )


@pytest.fixture
def probe_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(locate, "probe_version", lambda spec, command: (0, 12, 0))


def test_latest_releases() -> None:
    http = openocd_http()
    openocd = manager.latest_release("openocd", http)
    assert openocd is not None and openocd.version == "0.12.0-7"
    assert openocd.checksum_url == BASE + "sha"
    ofl = manager.latest_release("openfpgaloader", http)
    assert ofl is not None and ofl.version == "1.1.1"


def test_latest_release_not_published() -> None:
    class NotFound(FakeHttp):
        def get(self, url: str) -> bytes:
            raise urllib.error.HTTPError(url, 404, "Not Found", Message(), None)

    assert manager.latest_release("openfpgaloader", NotFound({})) is None


def test_latest_release_network_error() -> None:
    with pytest.raises(ToolError):
        manager.latest_release("openocd", FakeHttp({}))


def test_install_and_locate(probe_ok, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    http = openocd_http()
    release = manager.latest_release("openocd", http)
    assert release is not None
    steps: list[str] = []
    item = manager.install(release, http, lambda f, t: steps.append(t))
    assert item.active and item.executable.name == "openocd.exe"
    assert item.executable.parent.name == "bin"  # top-level folder stripped
    assert item.executable.parent.parent == manager.tool_dir("openocd") / "0.12.0-7"
    assert "Rozpakowanie" in steps and steps[-1] == "Zainstalowano"
    monkeypatch.setenv("PATH", str(tmp_path))
    info = locate.find_tool("openocd")
    assert info is not None and info.source == "manager"


def test_checksum_mismatch_rejected(probe_ok) -> None:  # type: ignore[no-untyped-def]
    http = openocd_http(sha="0" * 64)
    release = manager.latest_release("openocd", http)
    assert release is not None
    with pytest.raises(ToolError, match="SHA-256"):
        manager.install(release, http)
    assert manager.installed("openocd") == []


def test_zip_slip_rejected(probe_ok) -> None:  # type: ignore[no-untyped-def]
    archive = make_zip({"bin/openocd.exe": b"x", "../evil.txt": b"x"})
    http = openocd_http(archive)
    release = manager.latest_release("openocd", http)
    assert release is not None
    with pytest.raises(ToolError):
        manager.install(release, http)


def test_broken_tool_not_activated(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(locate, "probe_version", lambda spec, command: None)
    http = openocd_http()
    release = manager.latest_release("openocd", http)
    assert release is not None
    with pytest.raises(ToolError, match="nie uruchamia"):
        manager.install(release, http)
    assert manager.active_executable("openocd") is None


def test_versions_activate_and_remove(probe_ok) -> None:  # type: ignore[no-untyped-def]
    http = openocd_http()
    release = manager.latest_release("openocd", http)
    assert release is not None
    manager.install(release, http)
    older = manager.Release("openocd", "0.11.0-1", release.url, release.checksum_url, OPENOCD_NAME)
    manager.install(older, http)
    assert [i.version for i in manager.installed("openocd") if i.active] == ["0.11.0-1"]
    manager.activate("openocd", "0.12.0-7")
    assert manager.remove_inactive("openocd") == ["0.11.0-1"]
    assert [i.version for i in manager.installed("openocd")] == ["0.12.0-7"]
    with pytest.raises(ToolError):
        manager.activate("openocd", "9.9")


def test_checksum_file_formats() -> None:
    digest = "a" * 64
    assert manager._expected_sha(digest, "x.zip") == digest
    assert manager._expected_sha(f"{digest} *x.zip", "x.zip") == digest
    with pytest.raises(ToolError):
        manager._expected_sha("nonsense", "x.zip")


def test_licence_texts_present() -> None:
    names = set(licenses.available_texts())
    for dependency in licenses.DEPENDENCIES:
        assert set(dependency.texts) <= names, dependency.distribution
        assert dependency.version != "?"
    assert "GNU LESSER GENERAL PUBLIC LICENSE" in licenses.text("LGPL-3.0.txt")
    assert "MIT" in licenses.text("MIT-Uniprog.txt")
    assert licenses.PYTHON_LICENSE in names and "PYTHON SOFTWARE FOUNDATION" in licenses.text(
        licenses.PYTHON_LICENSE
    )


def test_updates_unsupported_in_development() -> None:
    assert not updater.updates_supported()
    assert updater.check() is None
