"""Operation log in JSON Lines (doc/app/dane.md, chapter 5)."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from uniprog.storage import paths

log = logging.getLogger(__name__)


def jobs_file() -> Path:
    return paths.logs_dir() / "jobs.jsonl"


def append(record: dict[str, Any], path: Path | None = None) -> None:
    path = path or jobs_file()
    entry = {"time": datetime.now().astimezone().isoformat(timespec="seconds"), **record}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as exc:
        log.warning("Job log not written: %s", exc)


def read(path: Path | None = None) -> list[dict[str, Any]]:
    path = path or jobs_file()
    if not path.exists():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries
