"""Program entry point: `python -m uniprog [--sim]`."""

import argparse
import sys

from uniprog import __version__


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="uniprog")
    parser.add_argument("--sim", action="store_true", help="use the simulated programmer")
    parser.add_argument("--version", action="version", version=f"uniprog {__version__}")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    # Velopack hooks must run before anything else (ADR 0008).
    from uniprog.update.velopack import run_startup_hooks

    run_startup_hooks()
    args = parse_args(sys.argv[1:] if argv is None else argv)

    from uniprog.gui.app import run

    return run(simulated=args.sim)


if __name__ == "__main__":
    sys.exit(main())
