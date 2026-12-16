"""CSV boundaries shared by the independent prediction and evaluation passes."""

import csv
from collections.abc import Iterable
from pathlib import Path

Row = dict[str, str]


def read(path: Path) -> list[Row]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def write(path: Path, rows: list[Row], columns: list[str] | None = None) -> None:
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=columns or list(rows[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def index(rows: Iterable[Row], key: str) -> dict[str, Row]:
    result = {}
    for row in rows:
        if not row[key] or row[key] in result:
            raise ValueError(f"missing or duplicate {key}: {row[key]!r}")
        result[row[key]] = row
    return result
