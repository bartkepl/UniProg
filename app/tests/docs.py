"""Helpers reading Markdown tables from the project documentation (compliance tests)."""

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SPEC = REPO / "doc" / "uniprog.md"
APP_DOC = REPO / "doc" / "app"


def table_after(path: Path, heading: str, index: int = 0) -> list[list[str]]:
    """Body rows of the index-th table in the section that starts with ``heading``."""
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == heading)
    tables: list[list[list[str]]] = []
    current: list[list[str]] = []
    for line in lines[start + 1 :]:
        if line.startswith("#"):
            break
        if line.startswith("|"):
            current.append([c.strip() for c in line.strip().strip("|").split("|")])
        elif current:
            tables.append(current)
            current = []
    if current:
        tables.append(current)
    return tables[index][2:]  # skip header and separator rows


def strip_code(text: str) -> str:
    return text.replace("`", "").strip()
