"""Synthetic DuckDB warehouses for the snapshot builder tests.

Every number is drawn from a seeded generator. Nothing here is a measurement.
"""

from __future__ import annotations

import json
import random
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import duckdb

from oura_lab.storage import connect, create_schema

FIRST_NIGHT = date(2024, 3, 1)
SEED = 20261222
_LEVELS = ("limited", "adequate", "solid", "strong", "exceptional")


def write_warehouse(
    path: Path,
    nights: int,
    *,
    first: date = FIRST_NIGHT,
    with_stress: bool = True,
    with_naps: bool = True,
    weights: int = 0,
    seed: int = SEED,
    with_hub: bool = True,
    with_vitals: bool = True,
    with_activity: bool = True,
    with_resilience: bool = False,
    rest_periods: Sequence[tuple[date, date | None]] = (),
    with_heart: bool = True,
) -> date:
    """Create a schema-backed warehouse of ``nights`` consecutive synthetic nights.

    Args:
        path: The DuckDB file to create.
        nights: Number of consecutive nights. Zero leaves every table empty.
        first: The first night.
        with_stress: Whether to store a daily stress row per night.
        with_naps: Whether every third night has an afternoon nap.
        weights: Number of ``personal_info`` rows to store, one per night.
        seed: Seed of the generator.
        with_hub: Whether nights carry an efficiency and a 5 minute phase string, and whether
            most days have a ``sleep_time`` window. They use their own generator, so the other
            columns are the same with or without them.
        with_vitals: Whether nights carry a breathing rate and 5 minute heart rate and HRV series,
            and whether readiness rows carry a temperature trend. They use their own generator.
        with_activity: Whether activity rows carry calories, the walking equivalent, low activity
            and non wear time, and a 5 minute class string. They use their own generator.
        with_resilience: Whether to store a resilience level per night.
        rest_periods: Rest mode periods to store, as start and end days. An end of None is open.
        with_heart: Whether to store awake heart rate, workouts and sessions.

    Returns:
        The last night, or ``first`` minus one day when there are none.
    """
    rng = random.Random(seed)
    hub_rng = random.Random(seed + 7)
    vitals_rng = random.Random(seed + 13)
    activity_rng = random.Random(seed + 19)
    connection = connect(path)
    create_schema(connection)
    for index in range(nights):
        day = first + timedelta(days=index)
        start = datetime(day.year, day.month, day.day, 23, tzinfo=UTC) - timedelta(
            days=1, minutes=-rng.randrange(-30, 30)
        )
        end = datetime(day.year, day.month, day.day, 7, tzinfo=UTC) + timedelta(
            minutes=rng.randrange(-20, 20)
        )
        seconds = int(rng.uniform(5.5, 8.8) * 3600)
        connection.execute(
            """
            INSERT INTO sleep (
                id, day, type, bedtime_start, bedtime_end, total_sleep_duration,
                latency, average_hrv, lowest_heart_rate, awake_time,
                deep_sleep_duration, rem_sleep_duration, light_sleep_duration,
                efficiency, sleep_phase_5_min, average_breath, heart_rate, hrv
            ) VALUES (?, ?, 'long_sleep', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                f"s{index}",
                day,
                start.isoformat(),
                end.isoformat(),
                seconds,
                rng.randrange(300, 1500),
                rng.randrange(30, 80),
                rng.randrange(44, 60),
                rng.randrange(300, 1200),
                rng.randrange(3000, 5400),
                rng.randrange(4000, 7000),
                rng.randrange(9000, 14000),
                hub_rng.randrange(80, 98) if with_hub else None,
                _phase_string(hub_rng, (end - start).seconds // 300) if with_hub else None,
                *_vitals(vitals_rng, start, (end - start).seconds // 300, with_vitals),
            ],
        )
        if with_hub and index % 9 != 7:
            offset = -5400 + hub_rng.randrange(-1800, 1800)
            connection.execute(
                """
                INSERT INTO sleep_time (id, day, optimal_bedtime, recommendation, status)
                VALUES (?, ?, ?, 'follow_optimal_bedtime', 'optimal_bedtime_found')
                """,
                [
                    f"o{index}",
                    day,
                    json.dumps(
                        {"day_tz": 7200, "start_offset": offset, "end_offset": offset + 3600}
                    ),
                ],
            )
        if with_naps and index % 3 == 0:
            nap_start = datetime(day.year, day.month, day.day, 14, tzinfo=UTC)
            connection.execute(
                """
                INSERT INTO sleep (id, day, type, bedtime_start, bedtime_end, total_sleep_duration)
                VALUES (?, ?, 'late_nap', ?, ?, 2400)
                """,
                [f"n{index}", day, nap_start.isoformat(), (nap_start).isoformat()],
            )
        connection.execute(
            """
            INSERT INTO daily_readiness (
                id, day, score, temperature_deviation, temperature_trend_deviation
            ) VALUES (?, ?, ?, ?, ?)
            """,
            [
                f"r{index}",
                day,
                rng.randrange(55, 95),
                round(rng.uniform(-0.6, 0.6), 2),
                round(vitals_rng.uniform(-0.3, 0.3), 2) if with_vitals else None,
            ],
        )
        connection.execute(
            """
            INSERT INTO daily_activity (
                id, day, steps, medium_activity_time, high_activity_time, sedentary_time,
                active_calories, total_calories, equivalent_walking_distance,
                low_activity_time, non_wear_time, class_5_min
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                f"a{index}",
                day,
                rng.randrange(2500, 14000),
                rng.randrange(600, 3600),
                rng.randrange(0, 1800),
                rng.randrange(18000, 36000),
                *_activity_extras(activity_rng, with_activity),
            ],
        )
        if with_stress:
            connection.execute(
                """
                INSERT INTO daily_stress (id, day, stress_high, recovery_high, day_summary)
                VALUES (?, ?, ?, ?, 'normal')
                """,
                [f"t{index}", day, rng.randrange(0, 7200), rng.randrange(0, 9000)],
            )
        if with_resilience:
            connection.execute(
                "INSERT INTO daily_resilience (id, day, level) VALUES (?, ?, ?)",
                [f"z{index}", day, _LEVELS[index % len(_LEVELS)]],
            )
    for index, (start, end) in enumerate(rest_periods):
        connection.execute(
            "INSERT INTO rest_mode_period (id, start_day, end_day) VALUES (?, ?, ?)",
            [f"m{index}", start, end],
        )
    if with_heart:
        _write_heart(connection, nights, first)
    for index in range(weights):
        synced = datetime(first.year, first.month, first.day, 9, tzinfo=UTC) + timedelta(days=index)
        connection.execute(
            "INSERT INTO personal_info (id, weight, synced_at) VALUES (?, ?, ?)",
            [
                f"p{index}",
                round(70.0 + 0.05 * index + rng.uniform(-0.2, 0.2), 1),
                synced.replace(tzinfo=None),
            ],
        )
    connection.close()
    return first + timedelta(days=nights - 1)


def _activity_extras(
    rng: random.Random, with_activity: bool
) -> tuple[int | None, int | None, int | None, int | None, int | None, str | None]:
    """Return calories, the walking equivalent, low and non wear seconds, and a class string."""
    if not with_activity:
        return None, None, None, None, None, None
    classes = "".join(rng.choices("012345", weights=(1, 5, 3, 2, 1, 1), k=288))
    return (
        rng.randrange(180, 900),
        rng.randrange(1800, 3400),
        rng.randrange(2500, 12000),
        rng.randrange(9000, 20000),
        rng.randrange(0, 3600),
        classes,
    )


def _phase_string(rng: random.Random, steps: int) -> str:
    """Return ``steps`` synthetic 5 minute phases that start awake and end awake."""
    body = rng.choices("1234", weights=(2, 5, 2, 1), k=max(steps - 4, 0))
    return "44" + "".join(body) + "44"


def _vitals(
    rng: random.Random, start: datetime, steps: int, with_vitals: bool
) -> tuple[float | None, str | None, str | None]:
    """Return a breathing rate and the 5 minute heart rate and HRV series JSON of one night."""
    if not with_vitals:
        return None, None, None
    stamp = start.isoformat()
    rate = [None if step == 0 else rng.randrange(46, 66) for step in range(steps)]
    beat = [None if step < 2 else rng.randrange(25, 70) for step in range(steps)]
    return (
        round(rng.uniform(13.5, 16.5), 2),
        json.dumps({"interval": 300.0, "items": rate, "timestamp": stamp}),
        json.dumps({"interval": 300.0, "items": beat, "timestamp": stamp}),
    )


def _write_heart(connection: duckdb.DuckDBPyConnection, nights: int, first: date) -> None:
    """Store synthetic awake heart rate, workouts and sessions for ``nights`` days."""
    rng = random.Random(SEED + 29)
    for index in range(nights):
        day = first + timedelta(days=index)
        samples = (
            (10, 62 + rng.randrange(0, 8)),
            (14, 74 + rng.randrange(0, 10)),
            (18, 70 + rng.randrange(0, 8)),
        )
        for hour, bpm in samples:
            stamp = f"{day.isoformat()}T{hour:02d}:00:00-06:00"
            connection.execute(
                'INSERT INTO heartrate (id, "timestamp", bpm, source) VALUES (?, ?, ?, ?)',
                [f"{stamp}|awake", stamp, bpm, "awake"],
            )
        if index % 4 == 1:
            start = f"{day.isoformat()}T17:00:00-06:00"
            end = f"{day.isoformat()}T17:40:00-06:00"
            connection.execute(
                """
                INSERT INTO workout (
                    id, activity, calories, day, intensity, start_datetime, end_datetime
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [f"w{index}", "walking", 210.0, day, "moderate", start, end],
            )
            for minute in range(0, 40, 5):
                stamp = f"{day.isoformat()}T17:{minute:02d}:00-06:00"
                connection.execute(
                    'INSERT INTO heartrate (id, "timestamp", bpm, source) VALUES (?, ?, ?, ?)',
                    [f"{stamp}|workout", stamp, 120 + rng.randrange(0, 12), "workout"],
                )
        if index % 6 == 2:
            start = f"{day.isoformat()}T21:10:00-06:00"
            end = f"{day.isoformat()}T21:22:00-06:00"
            connection.execute(
                """
                INSERT INTO session (id, day, type, start_datetime, end_datetime)
                VALUES (?, ?, ?, ?, ?)
                """,
                [f"s{index}", day, "relaxation", start, end],
            )
        if index >= max(0, nights - 14):
            for step in range(0, 288, 6):
                hour = step * 5 // 60
                minute = (step * 5) % 60
                if hour < 7 or hour >= 22:
                    continue
                stamp = f"{day.isoformat()}T{hour:02d}:{minute:02d}:00-06:00"
                connection.execute(
                    'INSERT INTO heartrate (id, "timestamp", bpm, source) VALUES (?, ?, ?, ?)',
                    [f"{stamp}|awake-curve", stamp, 64 + rng.randrange(0, 16), "awake"],
                )


def clock_after(last_night: date) -> float:
    """Return a Unix time at noon UTC the day after ``last_night``."""
    moment = datetime(last_night.year, last_night.month, last_night.day, 12, tzinfo=UTC)
    return (moment + timedelta(days=1)).timestamp()


def add_tags(path: Path, days: list[date], code: str) -> None:
    """Store one synthetic tag per day in ``enhanced_tag``."""
    connection = connect(path)
    for index, day in enumerate(days):
        moment = datetime(day.year, day.month, day.day, 20, tzinfo=UTC)
        connection.execute(
            """
            INSERT INTO enhanced_tag (id, tag_type_code, start_time, start_day, comment)
            VALUES (?, ?, ?, ?, 'synthetic comment')
            """,
            [f"g{index}", code, moment.isoformat(), day],
        )
    connection.close()
