"""Program entry point: `python -m uniprog [--sim]`."""

import argparse
import sys

from uniprog import __version__


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="uniprog")
    parser.add_argument("--sim", action="store_true", help="use the simulated programmer")
    parser.add_argument("--version", action="version", version=f"uniprog {__version__}")
    return parser.parse_args(argv)


def run_fake_tool(name: str, args: list[str]) -> int:
    """Simulated external tool for the demonstration mode of the packaged program."""
    import importlib

    module = importlib.import_module(f"uniprog.tools.fakes.{name}")
    return int(module.main(args))


def main(argv: list[str] | None = None) -> int:
    raw = sys.argv[1:] if argv is None else argv
    if raw[:1] == ["--fake-tool"] and len(raw) > 1:
        return run_fake_tool(raw[1], raw[2:])
    # Velopack hooks must run before anything else (ADR 0008).
    from uniprog.update.velopack import run_startup_hooks

    run_startup_hooks()
    args = parse_args(raw)

    from uniprog.gui.app import run

    return run(simulated=args.sim)


if __name__ == "__main__":
    sys.exit(main())
