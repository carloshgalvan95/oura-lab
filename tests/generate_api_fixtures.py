"""Write seeded synthetic API fixtures.

Run from the repository root:

    uv run python tests/generate_api_fixtures.py
"""

from __future__ import annotations

import json
import random
from pathlib import Path

SEED = 20261201
OUT = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "api"


def _days(count: int) -> list[str]:
    return [f"2024-06-{day:02d}" for day in range(1, count + 1)]


def _wave(rng: random.Random, count: int) -> list[float]:
    return [round(rng.uniform(-1.0, 1.0), 2) for _ in range(count)]


def _line(block_id: str, count: int, *, early: bool) -> dict[str, object]:
    rng = random.Random(SEED + count)
    return {
        "type": "line",
        "id": block_id,
        "n": count,
        "early": early,
        "days": _days(count),
        "index": _wave(rng, count),
    }


def _kg(count: int) -> list[float | None]:
    """A rising series with noise and gaps. Null is a missing night, not zero."""
    rng = random.Random(SEED + 41)
    values: list[float | None] = []
    for index in range(count):
        if count > 1 and index % 6 == 4:
            values.append(None)
        else:
            drift = 0.004 * index
            values.append(round(1.1 + drift + rng.uniform(-0.08, 0.08), 2))
    return values


def _stacked_series(count: int) -> list[dict[str, object]]:
    """Four generic bands. A null night is absent from that band."""
    rng = random.Random(SEED + 77)
    names = ("band-a", "band-b", "band-c", "band-d")
    series: list[dict[str, object]] = []
    for offset, name in enumerate(names):
        values: list[float | None] = []
        for index in range(count):
            if count > 2 and (index + offset) % 9 == 8:
                values.append(None)
            else:
                base = 0.15 + 0.05 * offset
                values.append(round(base + rng.uniform(0.0, 0.1), 2))
        series.append({"name": name, "values": values})
    return series


def _forest_tests() -> list[dict[str, object]]:
    """Six synthetic rows: mixed signs, a crossing interval, a wide interval, and n below 5."""
    return [
        {
            "exposure": "habit-a",
            "outcome": "index",
            "n_with": 12,
            "n_without": 16,
            "n": 28,
            "g": 0.42,
            "ci_low": 0.1,
            "ci_high": 0.7,
            "p": 0.04,
            "q": 0.08,
            "early": False,
        },
        {
            "exposure": "habit-b",
            "outcome": "index",
            "n_with": 8,
            "n_without": 10,
            "n": 18,
            "g": -0.35,
            "ci_low": -0.8,
            "ci_high": 0.05,
            "p": 0.2,
            "q": 0.3,
            "early": False,
        },
        {
            "exposure": "habit-c",
            "outcome": "index",
            "n_with": 6,
            "n_without": 7,
            "n": 13,
            "g": 0.9,
            "ci_low": 0.2,
            "ci_high": 1.6,
            "p": 0.1,
            "q": 0.2,
            "early": True,
        },
        {
            "exposure": "habit-d",
            "outcome": "index",
            "n_with": 2,
            "n_without": 2,
            "n": 4,
            "g": -0.15,
            "ci_low": -1.2,
            "ci_high": 0.9,
            "p": 0.5,
            "q": 0.6,
            "early": True,
        },
        {
            "exposure": "habit-e",
            "outcome": "index",
            "n_with": 14,
            "n_without": 14,
            "n": 28,
            "g": 0.05,
            "ci_low": -0.05,
            "ci_high": 0.15,
            "p": 0.4,
            "q": 0.5,
            "early": False,
        },
        {
            "exposure": "habit-f",
            "outcome": "index",
            "n_with": 9,
            "n_without": 11,
            "n": 20,
            "g": 0.55,
            "ci_low": 0.2,
            "ci_high": 0.9,
            "p": 0.02,
            "q": 0.05,
            "early": False,
        },
    ]


def _lag_cells() -> list[dict[str, object]]:
    """Pairs at lags 0 to 2, mixed signs, one missing rho, one low n, and one unpaired lag."""
    rows = [
        ("steps", "hrv", 0, 18, 0.42, False),
        ("steps", "hrv", 1, 16, 0.61, False),
        ("steps", "hrv", 2, 14, 0.22, True),
        ("bed_min", "lat_min", 0, 12, -0.38, False),
        ("bed_min", "lat_min", 2, 11, -0.2, True),
        ("nap_h", "night_h", 1, 9, 0.15, True),
        ("nap_h", "night_h", 2, 4, 0.55, True),
        ("stress_bal", "hrv", 1, 8, None, False),
    ]
    cells: list[dict[str, object]] = []
    for predictor, outcome, lag, n, rho, early in rows:
        cells.append(
            {
                "predictor": predictor,
                "outcome": outcome,
                "lag": lag,
                "n": n,
                "rho": rho,
                "p": 0.2,
                "q": 0.4,
                "early": early,
            }
        )
    return cells


def _blocks(count: int, *, early: bool) -> list[dict[str, object]]:
    rng = random.Random(SEED)
    days = _days(count)
    return [
        _line("fatigue", count, early=early),
        {
            "type": "scatter",
            "id": "weight",
            "n": count,
            "early": early,
            "days": days,
            "kg": _kg(count),
            "weekly_slope": 0.028,
            "slope_low": 0.0,
            "slope_high": 0.05,
        },
        {
            "type": "columns",
            "id": "stress_balance",
            "n": count,
            "early": early,
            "days": days,
            "balance": _wave(rng, count),
        },
        {
            "type": "bars",
            "id": "forest",
            "n": count,
            "early": True,
            "tests": _forest_tests(),
        },
        {
            "type": "heatmap",
            "id": "lagmap",
            "n": count,
            "early": True,
            "cells": _lag_cells(),
        },
        {
            "type": "stacked",
            "id": "bands",
            "n": count,
            "early": early,
            "days": days,
            "series": _stacked_series(count),
        },
    ]


def _snapshot(*, quiet: bool, stale: bool, count: int, early: bool) -> dict[str, object]:
    mode = "hold" if quiet else "recover"
    line = (
        "Quiet day. Nothing stands outside the baseline."
        if quiet
        else "Synthetic index moved with the band."
    )
    return {
        "schema_version": "1",
        "stale": stale,
        "meta": {"slot": "weekday_morning", "quiet": quiet},
        "verdict": {"mode": mode, "line": line},
        "blocks": _blocks(count, early=early),
    }


def fixtures() -> dict[str, object]:
    """Return every committed API fixture, keyed by file name."""
    normal = _snapshot(quiet=False, stale=False, count=28, early=False)
    quiet = _snapshot(quiet=True, stale=False, count=28, early=False)
    early = _snapshot(quiet=False, stale=False, count=9, early=True)
    empty = {
        "schema_version": "1",
        "stale": False,
        "meta": {"slot": "weekday_evening", "quiet": False},
        "verdict": {"mode": "hold", "line": "No points to draw."},
        "blocks": [
            {
                "type": "line",
                "id": "fatigue",
                "n": 0,
                "early": True,
                "days": [],
                "index": [],
            }
        ],
    }
    stale = _snapshot(quiet=False, stale=True, count=28, early=False)
    return {
        "normal_day.json": normal,
        "quiet_day.json": quiet,
        "early_signal.json": early,
        "empty_block.json": empty,
        "chart_short.json": _snapshot(quiet=False, stale=False, count=4, early=True),
        "chart_forest_one.json": {
            "schema_version": "1",
            "stale": False,
            "meta": {"slot": "weekday_morning", "quiet": False},
            "verdict": {"mode": "hold", "line": "Synthetic index moved with the band."},
            "blocks": [
                {
                    "type": "bars",
                    "id": "forest",
                    "n": 10,
                    "early": False,
                    "tests": [_forest_tests()[0]],
                }
            ],
        },
        "chart_lag_one.json": {
            "schema_version": "1",
            "stale": False,
            "meta": {"slot": "weekday_morning", "quiet": False},
            "verdict": {"mode": "hold", "line": "Synthetic index moved with the band."},
            "blocks": [
                {
                    "type": "heatmap",
                    "id": "lagmap",
                    "n": 16,
                    "early": False,
                    "cells": [_lag_cells()[1]],
                }
            ],
        },
        "chart_forest_empty.json": {
            "schema_version": "1",
            "stale": False,
            "meta": {"slot": "weekday_evening", "quiet": False},
            "verdict": {"mode": "hold", "line": "No points to draw."},
            "blocks": [
                {
                    "type": "bars",
                    "id": "forest",
                    "n": 0,
                    "early": False,
                    "tests": [],
                },
                {
                    "type": "heatmap",
                    "id": "lagmap",
                    "n": 0,
                    "early": False,
                    "cells": [],
                },
            ],
        },
        "chart_empty_series.json": {
            "schema_version": "1",
            "stale": False,
            "meta": {"slot": "weekday_evening", "quiet": False},
            "verdict": {"mode": "hold", "line": "No points to draw."},
            "blocks": [
                {
                    "type": "scatter",
                    "id": "weight",
                    "n": 0,
                    "early": False,
                    "days": [],
                    "kg": [],
                },
                {
                    "type": "stacked",
                    "id": "bands",
                    "n": 0,
                    "early": False,
                    "days": [],
                    "series": [],
                },
            ],
        },
        "stale_snapshot.json": stale,
        "status_ok.json": {
            "schema_version": "1",
            "needs_reauth": False,
            "sync_state": "ok",
            "stale": False,
        },
        "status_needs_reauth.json": {
            "schema_version": "1",
            "needs_reauth": True,
            "sync_state": "error",
            "stale": True,
        },
        "consent_yes.json": {
            "schema_version": "1",
            "consented": True,
            "text_version": "2024-01",
            "scopes": ["daily"],
        },
        "consent_no.json": {
            "schema_version": "1",
            "consented": False,
            "text_version": "2024-01",
            "scopes": [],
        },
    }


def main() -> None:
    """Write the fixtures under tests/fixtures/api."""
    OUT.mkdir(parents=True, exist_ok=True)
    for name, payload in fixtures().items():
        path = OUT / name
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(fixtures())} fixtures")


if __name__ == "__main__":
    main()
