"""Build the one-folder program (PyInstaller) and prepare it for ``vpk pack``.

Usage::

    python packaging/build.py [--version 1.0.0]

Result: ``dist/uniprog`` with ``uniprog.exe``, the ``licenses`` folder,
THIRD_PARTY_LICENSES.md (WF-93, WN-07) and the ``bin`` folder with wdi-simple.exe (WinUSB
installer, ADR 0018) taken from ``packaging/bin`` — the artifact of the ``wdi-simple``
workflow (``gh run download -n wdi-simple -D app/packaging/bin``). Without it the program
offers only the Zadig instructions. The version must match ``uniprog.__version__``.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", default="")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / "src"))
    from uniprog import __version__

    if args.version and args.version != __version__:
        print(f"version mismatch: tag {args.version}, package {__version__}", file=sys.stderr)
        return 1
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--distpath",
            str(ROOT / "dist"),
            "--workpath",
            str(ROOT / "build"),
            str(ROOT / "packaging" / "uniprog.spec"),
        ],
        check=True,
    )
    target = ROOT / "dist" / "uniprog"
    licenses = target / "licenses"
    licenses.mkdir(exist_ok=True)
    for text in (ROOT / "src" / "uniprog" / "licenses").glob("*.txt"):
        shutil.copy(text, licenses / text.name)
    shutil.copy(ROOT / "THIRD_PARTY_LICENSES.md", target / "THIRD_PARTY_LICENSES.md")
    binaries = ROOT / "packaging" / "bin"
    if (binaries / "wdi-simple.exe").is_file():
        shutil.copytree(binaries, target / "bin", dirs_exist_ok=True)
        for text in binaries.glob("*.txt"):
            shutil.copy(text, licenses / text.name)
    else:
        print("warning: packaging/bin/wdi-simple.exe missing - package without WinUSB installer")
    # Smoke test: the packaged program answers --version and runs a simulated tool.
    exe = target / "uniprog.exe"
    for command in ([str(exe), "--fake-tool", "openocd", "--version"],):
        done = subprocess.run(command, capture_output=True, text=True, timeout=60)
        print(" ".join(command[1:]), "->", done.returncode, done.stdout.strip()[:80])
        if done.returncode != 0:
            return 1
    print(f"built {target} ({__version__})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
