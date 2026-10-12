"""Program log file: one file per day, kept 30 days (doc/app/architektura.md, 7)."""

import logging
import time
from datetime import date
from pathlib import Path

from uniprog.storage import paths

KEEP_DAYS = 30
FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"


def log_file(day: date | None = None) -> Path:
    day = day or date.today()
    return paths.logs_dir() / f"uniprog-{day.isoformat()}.log"


def remove_old(folder: Path, keep_days: int = KEEP_DAYS) -> None:
    limit = time.time() - keep_days * 86400
    for path in folder.glob("uniprog-*.log"):
        try:
            if path.stat().st_mtime < limit:
                path.unlink()
        except OSError:
            continue


def configure(level_file: str = "DEBUG") -> Path | None:
    """Log to the console (INFO) and to the daily file; returns the file path."""
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter(FORMAT))
    root.addHandler(console)
    path = log_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        remove_old(path.parent)
        handler = logging.FileHandler(path, encoding="utf-8")
    except OSError:
        return None
    handler.setLevel(getattr(logging, level_file.upper(), logging.DEBUG))
    handler.setFormatter(logging.Formatter(FORMAT))
    root.addHandler(handler)
    return path
