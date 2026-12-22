"""Synthetic DuckDB warehouses for the snapshot builder tests.

Every number is drawn from a seeded generator. Nothing here is a measurement.
"""

from __future__ import annotations

import random
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from oura_lab.storage import connect, create_schema

FIRST_NIGHT = date(2024, 3, 1)
SEED = 20261222


def write_warehouse(
    path: Path,
    nights: int,
    *,
    first: date = FIRST_NIGHT,
    with_stress: bool = True,
    with_naps: bool = True,
    weights: int = 0,
    seed: int = SEED,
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

    Returns:
        The last night, or ``first`` minus one day when there are none.
    """
    rng = random.Random(seed)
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
                deep_sleep_duration, rem_sleep_duration, light_sleep_duration
            ) VALUES (?, ?, 'long_sleep', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            INSERT INTO daily_readiness (id, day, score, temperature_deviation)
            VALUES (?, ?, ?, ?)
            """,
            [f"r{index}", day, rng.randrange(55, 95), round(rng.uniform(-0.6, 0.6), 2)],
        )
        connection.execute(
            """
            INSERT INTO daily_activity (
                id, day, steps, medium_activity_time, high_activity_time, sedentary_time
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                f"a{index}",
                day,
                rng.randrange(2500, 14000),
                rng.randrange(600, 3600),
                rng.randrange(0, 1800),
                rng.randrange(18000, 36000),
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
