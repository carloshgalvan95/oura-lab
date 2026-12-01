"""Load the synthetic daily metric fixture and fail on a bad table."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "daily_metric.csv"
REQUIRED: tuple[str, ...] = ("day", "metric_value")


def load_daily_metric(path: Path) -> list[dict[str, str]]:
    """Load a daily metric CSV and reject a missing or empty column.

    Args:
        path: Path to a CSV file with the required columns.

    Returns:
        One dictionary per data row.

    Raises:
        ValueError: When the header, a required column, or a cell is missing.
    """
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames
        if fieldnames is None:
            raise ValueError(f"missing header in {path.name}")
        missing = [name for name in REQUIRED if name not in fieldnames]
        if missing:
            joined = ", ".join(missing)
            raise ValueError(f"missing columns: {joined}")
        rows = list(reader)
    if not rows:
        raise ValueError(f"no rows in {path.name}")
    for index, row in enumerate(rows, start=1):
        for name in REQUIRED:
            value = row.get(name)
            if value is None or value.strip() == "":
                raise ValueError(f"empty column {name} on row {index}")
    return rows


def test_synthetic_daily_metric_loads() -> None:
    """The checked-in fixture has the invented rows and the required columns."""
    rows = load_daily_metric(FIXTURE)
    assert len(rows) == 5
    assert [row["day"] for row in rows] == [
        "2020-01-01",
        "2020-01-02",
        "2020-01-03",
        "2020-01-04",
        "2020-01-05",
    ]
    assert [row["metric_value"] for row in rows] == ["1", "2", "3", "2", "4"]


def test_missing_column_raises(tmp_path: Path) -> None:
    """A table without a required column is an error, not a silent skip."""
    path = tmp_path / "bad.csv"
    path.write_text("day\n2020-01-01\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing columns"):
        load_daily_metric(path)


def test_empty_value_raises(tmp_path: Path) -> None:
    """An empty cell is an error. Missing is never treated as zero."""
    path = tmp_path / "bad.csv"
    path.write_text("day,metric_value\n2020-01-01,\n", encoding="utf-8")
    with pytest.raises(ValueError, match="empty column"):
        load_daily_metric(path)
