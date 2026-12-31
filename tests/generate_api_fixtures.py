"""Write seeded synthetic API fixtures.

Run from the repository root:

    uv run python tests/generate_api_fixtures.py
"""

from __future__ import annotations

import json
import math
import random
from datetime import date, datetime, timedelta
from pathlib import Path

from oura_lab.brief.derived import (
    aligned_ewma,
    base_band,
    cumulative_sum,
    series_modes,
    stacked_total,
    theil_sen_anchor,
    weekday_mean_and_n,
    window_dates,
)
from oura_lab.brief.effects import FOREST_CI_LEVEL
from oura_lab.brief.frame import DayRow
from oura_lab.brief.indices import cusum_shift
from oura_lab.brief.sleep import StressBalance, stress_balance
from oura_lab.brief.verdict import PUSH_AT, RECOVER_AT
from oura_lab.brief.vitals_hub import personal_band
from oura_lab.brief.weight import WEIGHT_CI_LEVEL

SEED = 20261201
FIXTURE_BASE_FLOOR = 0.05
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


HUB_HYPNOGRAM_NIGHTS = 28
HUB_OVERNIGHT_NIGHTS = 14
HUB_STEP_MIN = 5


def _night_phases(rng: random.Random) -> str:
    """One synthetic 5 minute hypnogram: 4 or 5 cycles, deep early and REM late."""
    phases: list[str] = ["4"] * rng.randint(1, 5)
    for cycle in range(rng.randint(4, 5)):
        phases += ["2"] * rng.randint(3, 6)
        phases += ["1"] * max(1, rng.randint(6, 9) - 2 * cycle)
        phases += ["2"] * rng.randint(1, 3)
        phases += ["3"] * min(rng.randint(3, 5) + 2 * cycle, 14)
        if rng.random() < 0.35:
            phases += ["4"] * rng.randint(1, 2)
    phases += ["2"] * rng.randint(1, 3)
    phases += ["4"] * rng.randint(1, 2)
    return "".join(phases)


def _sleep_rows(count: int, drop: frozenset[int] = frozenset()) -> list[dict[str, object]]:
    """Synthetic nights shared by the sleep and night vitals domains. One seed for every size."""
    rng = random.Random(SEED + 1900)
    first = date(2024, 6, 1)
    rows: list[dict[str, object]] = []
    for index in range(count):
        phases = _night_phases(rng)
        start_minute = -90 + rng.randint(-45, 75)
        window_jitter = rng.randint(-30, 30)
        nap = index % 6 == 4
        nap_min = float(rng.randint(22, 48)) if nap else 0.0
        if index in drop:
            continue
        night = first + timedelta(days=index)
        start = (
            f"{(night - timedelta(days=1)).isoformat()}T"
            f"{((start_minute + 1440) // 60) % 24:02d}:{(start_minute + 1440) % 60:02d}:00+02:00"
        )
        span = len(phases) * HUB_STEP_MIN
        end_minute = start_minute + 1440 + span
        end_day = night - timedelta(days=1) + timedelta(days=end_minute // 1440)
        hour, minute = divmod(end_minute % 1440, 60)
        end = f"{end_day.isoformat()}T{hour:02d}:{minute:02d}:00+02:00"
        deep = float(phases.count("1") * HUB_STEP_MIN)
        light = float(phases.count("2") * HUB_STEP_MIN)
        rem = float(phases.count("3") * HUB_STEP_MIN)
        awake = float(phases.count("4") * HUB_STEP_MIN)
        total = deep + light + rem
        rows.append(
            {
                "index": index,
                "day": night.isoformat(),
                "total": total,
                "start": start,
                "end": end,
                "latency": float(len(phases) - len(phases.lstrip("4"))) * HUB_STEP_MIN,
                "efficiency": round(100.0 * total / span, 1),
                "deep": deep,
                "rem": rem,
                "light": light,
                "awake": awake,
                "naps": 1 if nap else 0,
                "nap_min": nap_min,
                "window_start": float(-90 + window_jitter) if index % 9 != 7 else None,
                "window_end": float(-90 + window_jitter + 60) if index % 9 != 7 else None,
                "phases": phases,
            }
        )
    return rows


def _sleep_domain(
    count: int,
    *,
    early: bool,
    drop: frozenset[int] = frozenset(),
    extras: bool = True,
) -> dict[str, object]:
    """Synthetic `domains.sleep`: one row per night, same seed for every window size."""
    rows = _sleep_rows(count, drop)
    oldest_with_hypnogram = max(0, len(rows) - HUB_HYPNOGRAM_NIGHTS)
    domain: dict[str, object] = {
        "id": "sleep",
        "n": len(rows),
        "early": early,
        "days": [row["day"] for row in rows],
        "title": "Sleep",
        "caption": f"n {len(rows)} nights in this window." + (" Early signal." if early else ""),
        "total_sleep_min": [row["total"] for row in rows],
        "bedtime_start": [row["start"] for row in rows],
        "bedtime_end": [row["end"] for row in rows],
        "latency_min": [row["latency"] for row in rows],
        "deep_min": [row["deep"] for row in rows],
        "rem_min": [row["rem"] for row in rows],
        "light_min": [row["light"] for row in rows],
        "awake_min": [row["awake"] for row in rows],
        "nap_count": [row["naps"] for row in rows],
        "nap_min": [row["nap_min"] for row in rows],
    }
    if extras:
        domain["efficiency_pct"] = [row["efficiency"] for row in rows]
        domain["oura_window_start_min"] = [row["window_start"] for row in rows]
        domain["oura_window_end_min"] = [row["window_end"] for row in rows]
        domain["hypnogram"] = [
            row["phases"] if position >= oldest_with_hypnogram else None
            for position, row in enumerate(rows)
        ]
        domain["hypnogram_step_min"] = HUB_STEP_MIN
    return domain


def _smooth(fraction: float) -> float:
    """Smoothstep from 0 to 1 over the unit interval."""
    clipped = min(max(fraction, 0.0), 1.0)
    return clipped * clipped * (3.0 - 2.0 * clipped)


def _night_curves(
    rng: random.Random, phases: str, hrv_level: float, hr_level: float
) -> tuple[list[int | None], list[int | None]]:
    """Synthetic overnight heart rate and HRV in 5 minute steps, one sample per hypnogram step.

    The heart rate falls to a nadir about two thirds of the way through the night and rises toward
    morning, and the HRV rises as it falls. A few samples are missing, as the ring leaves them.
    """
    steps = len(phases)
    heart: list[int | None] = []
    variability: list[int | None] = []
    for position in range(steps):
        fraction = position / max(steps - 1, 1)
        if fraction < 0.65:
            shape = 1.0 - _smooth(fraction / 0.65)
        else:
            shape = 0.8 * ((fraction - 0.65) / 0.35) ** 1.5
        awake = phases[position] == "4"
        rate = hr_level + 8.0 * shape + (3.5 if awake else 0.0) + rng.uniform(-1.2, 1.2)
        beat = hrv_level * (0.72 + 0.5 * (1.0 - shape)) + rng.uniform(-3.5, 3.5)
        missing = rng.random() < 0.06
        heart.append(None if position == 0 or missing else round(rate))
        variability.append(None if awake or position < 2 or missing else round(beat))
    return heart, variability


def _night_vitals_domain(
    count: int,
    *,
    early: bool,
    drop: frozenset[int] = frozenset(),
    extras: bool = True,
) -> dict[str, object]:
    """Synthetic `domains.night_vitals`, aligned with `domains.sleep` night by night."""
    rows = _sleep_rows(count, drop)
    rng = random.Random(SEED + 2000)
    hrv: list[float | None] = []
    lowest: list[float | None] = []
    breath: list[float | None] = []
    temp: list[float | None] = []
    trend: list[float | None] = []
    lowest_at: list[str | None] = []
    curves: list[tuple[list[int | None], list[int | None]]] = []
    for row in rows:
        index = int(str(row["index"]))
        phases = str(row["phases"])
        hrv_level = 46.0 + 7.0 * math.sin(index / 5.0) + rng.uniform(-4.0, 4.0)
        hr_level = 50.0 + 2.5 * math.sin(index / 7.0 + 1.0) + rng.uniform(-1.5, 1.5)
        heart_curve, hrv_curve = _night_curves(rng, phases, hrv_level, hr_level)
        present_hrv = [item for item in hrv_curve if item is not None]
        present_hr = [item for item in heart_curve if item is not None]
        hrv.append(None if index % 23 == 11 else float(round(sum(present_hrv) / len(present_hrv))))
        low = float(min(present_hr))
        lowest.append(low)
        at_step = heart_curve.index(int(low))
        clock = datetime.fromisoformat(str(row["start"])) + timedelta(
            minutes=at_step * HUB_STEP_MIN
        )
        lowest_at.append(clock.isoformat(timespec="minutes"))
        breath.append(None if index % 19 == 9 else round(14.6 + rng.uniform(-0.8, 0.9), 1))
        temp.append(
            None
            if index % 13 == 6
            else round(0.12 * math.sin(index / 6.0) + rng.uniform(-0.18, 0.18), 2)
        )
        trend.append(round(0.1 * math.sin(index / 9.0), 2))
        curves.append((heart_curve, hrv_curve))
    domain: dict[str, object] = {
        "id": "night_vitals",
        "n": len(rows),
        "early": early,
        "days": [row["day"] for row in rows],
        "title": "Night vitals",
        "caption": f"n {len(rows)} nights in this window." + (" Early signal." if early else ""),
        "average_hrv_ms": hrv,
        "lowest_hr_bpm": lowest,
        "average_breath": breath,
        "temperature_deviation_c": temp,
    }
    for prefix, series, digits in (
        ("hrv", hrv, 1),
        ("hr", lowest, 1),
        ("breath", breath, 1),
        ("temp", temp, 2),
    ):
        band = personal_band(series, digits)
        domain[f"{prefix}_base_low"] = None if band is None else band[0]
        domain[f"{prefix}_base_high"] = None if band is None else band[1]
    if extras:
        domain["temperature_trend_deviation_c"] = trend
        domain["lowest_hr_at"] = lowest_at
        oldest = max(0, len(rows) - HUB_OVERNIGHT_NIGHTS)
        domain["overnight_start"] = [
            row["start"] if position >= oldest else None for position, row in enumerate(rows)
        ]
        domain["overnight_step_s"] = HUB_STEP_MIN * 60
        domain["overnight_hr_bpm"] = [
            curve[0] if position >= oldest else None for position, curve in enumerate(curves)
        ]
        domain["overnight_hrv_ms"] = [
            curve[1] if position >= oldest and hrv[position] is not None else None
            for position, curve in enumerate(curves)
        ]
    return domain


HUB_CLASS_DAYS = 14
HUB_CLASS_STEPS = 288
HUB_REST_PERIODS = ((date(2024, 6, 12), date(2024, 6, 14)), (date(2024, 7, 20), date(2024, 7, 23)))
HUB_LEVELS = ("limited", "adequate", "solid", "strong", "exceptional")


def _day_classes(rng: random.Random, steps: int) -> str:
    """One synthetic 5 minute activity class day from 04:00: rest, a morning, bursts, an evening."""
    classes: list[str] = []
    for position in range(HUB_CLASS_STEPS):
        hour = 4 + position // 12
        if hour < 7 or hour >= 23:
            classes.append("1")
        elif hour in (8, 12, 17, 18) and rng.random() < 0.55:
            classes.append(rng.choice("34"))
        elif rng.random() < 0.04:
            classes.append("5" if rng.random() < 0.3 else "4")
        else:
            classes.append(rng.choice("2223"))
    return "".join(classes[:steps])


def _activity_domain(
    count: int,
    *,
    early: bool,
    drop: frozenset[int] = frozenset(),
    extras: bool = True,
) -> dict[str, object]:
    """Synthetic `domains.activity`: calendar days without gaps, one seed for every window size.

    Without extras only the required activity series are carried. With them the domain adds the
    daily stress summary, the resilience level, the rest mode periods, and the day curve of the
    latest days, and the last day is a partial day.
    """
    rng = random.Random(SEED + 2100)
    first = date(2024, 6, 1)
    days = [first + timedelta(days=index) for index in range(count)]
    rest = [
        {"start": start.isoformat(), "end": end.isoformat()}
        for start, end in HUB_REST_PERIODS
        if start <= days[-1] and end >= days[0]
    ]
    series: dict[str, list[object]] = {
        key: []
        for key in (
            "step_count",
            "active_kcal",
            "total_kcal",
            "walking_equivalent_m",
            "low_min",
            "medium_min",
            "high_min",
            "sedentary_min",
            "non_wear_min",
            "stress_min",
            "recovery_min",
            "stress_summary",
            "resilience_level",
            "class_5_min",
        )
    }
    present = 0
    for index, day in enumerate(days):
        partial = extras and index == count - 1
        resting = any(
            date.fromisoformat(item["start"]) <= day <= date.fromisoformat(item["end"])
            for item in rest
        )
        weekend = day.weekday() >= 5
        base = 4200 if resting else 7600 + (1800 if weekend else 0)
        steps = max(600, round(base + 3300 * math.sin(index / 3.7) + rng.uniform(-1500, 1500)))
        classes = _day_classes(rng, 150 if partial else HUB_CLASS_STEPS)
        stress = round(rng.uniform(40, 230))
        recovery = round(rng.uniform(25, 190))
        level = HUB_LEVELS[(index // 9 + (index % 3 == 0)) % len(HUB_LEVELS)]
        label = "stressful" if stress > 170 else "restored" if recovery > 1.4 * stress else "normal"
        if partial:
            steps = 2300
        if index in drop:
            for key in series:
                series[key].append(None)
            continue
        present += 1
        active = round(steps * 0.047 + rng.uniform(-25, 25))
        series["step_count"].append(steps)
        series["active_kcal"].append(active)
        series["total_kcal"].append(1780 + active)
        series["walking_equivalent_m"].append(round(steps * 0.78 + rng.uniform(-400, 400)))
        series["low_min"].append(round(150 + steps / 60 + rng.uniform(-20, 20), 1))
        series["medium_min"].append(round(steps / 260 + rng.uniform(0, 12), 1))
        series["high_min"].append(round(rng.uniform(0, 24), 1) if steps > 8000 else 0.0)
        series["sedentary_min"].append(round(560 - steps / 45 + rng.uniform(-30, 30), 1))
        series["non_wear_min"].append(round(rng.uniform(0, 70), 1) if index % 5 == 2 else 0.0)
        quiet = partial or index % 17 == 8
        series["stress_min"].append(None if quiet else float(stress))
        series["recovery_min"].append(None if quiet else float(recovery))
        series["stress_summary"].append(None if quiet else label)
        series["resilience_level"].append(None if index % 21 == 5 else level)
        recent = index >= count - HUB_CLASS_DAYS
        series["class_5_min"].append(classes if recent else None)
    domain: dict[str, object] = {
        "id": "activity",
        "n": present,
        "early": early,
        "days": [day.isoformat() for day in days],
        "title": "Activity",
        "caption": f"n {present} days in this window." + (" Early signal." if early else ""),
    }
    for key in (
        "step_count",
        "active_kcal",
        "total_kcal",
        "walking_equivalent_m",
        "low_min",
        "medium_min",
        "high_min",
        "sedentary_min",
        "non_wear_min",
    ):
        domain[key] = series[key]
    if extras:
        domain["partial_day"] = days[-1].isoformat()
        domain["stress_min"] = series["stress_min"]
        domain["recovery_min"] = series["recovery_min"]
        domain["stress_summary"] = series["stress_summary"]
        domain["resilience_level"] = series["resilience_level"]
        if rest:
            domain["rest_mode_periods"] = rest
        domain["class_5_min"] = series["class_5_min"]
        domain["class_step_min"] = HUB_STEP_MIN
        domain["class_start_min"] = 240
    return domain


HUB_HEART_CURVE_DAYS = 14
HUB_HEART_STEPS = 288
HUB_HEART_EVENT_DAYS = 28


def _heart_curve(rng: random.Random, workout_at: int | None) -> list[int | None]:
    """One synthetic 5 minute day curve. Unrecorded night hours stay gaps."""
    samples: list[int | None] = []
    for step in range(HUB_HEART_STEPS):
        hour = step * 5 // 60
        if hour < 7 or hour >= 22:
            samples.append(None)
            continue
        if step % 17 == 3:
            samples.append(None)
            continue
        base = 68 + int(8 * math.sin(step / 18.0)) + rng.randint(-3, 3)
        if workout_at is not None and workout_at <= step < workout_at + 10:
            base += 42
        samples.append(min(180, max(48, base)))
    return samples


def _heart_domain(
    count: int,
    *,
    early: bool,
    drop: frozenset[int] = frozenset(),
    extras: bool = True,
) -> dict[str, object]:
    """Synthetic `domains.heart`: awake range, and with extras the workouts, sessions and curve."""
    rng = random.Random(SEED + 2200)
    first = date(2024, 6, 1)
    days = [first + timedelta(days=index) for index in range(count)]
    hr_min: list[int | None] = []
    hr_max: list[int | None] = []
    hr_avg: list[int | None] = []
    curves: list[list[int | None] | None] = []
    workouts: list[dict[str, object]] = []
    sessions: list[dict[str, object]] = []
    present = 0
    event_from = max(0, count - HUB_HEART_EVENT_DAYS)
    curve_from = max(0, count - HUB_HEART_CURVE_DAYS)
    for index, day in enumerate(days):
        workout_today = extras and index >= event_from and index % 3 == 1
        session_today = extras and index >= event_from and index % 5 == 2
        if index in drop:
            hr_min.append(None)
            hr_max.append(None)
            hr_avg.append(None)
            curves.append(None)
        else:
            present += 1
            low = 54 + rng.randint(0, 6)
            high = 118 + rng.randint(0, 18) + (22 if workout_today else 0)
            mean = round((low + high) / 2) + rng.randint(-4, 4)
            hr_min.append(low)
            hr_max.append(high)
            hr_avg.append(min(high, max(low, mean)))
            workout_step = 17 * 12 if workout_today else None
            curve = _heart_curve(rng, workout_step) if extras and index >= curve_from else None
            curves.append(curve)
        if workout_today:
            stamp = f"{day.isoformat()}T17:00:00-06:00"
            end = f"{day.isoformat()}T17:48:00-06:00"
            workouts.append(
                {
                    "day": day.isoformat(),
                    "activity": "walking" if index % 2 else "running",
                    "duration_min": 48.0,
                    "intensity": ("easy", "moderate", "hard")[index % 3],
                    "kcal": None if index % 7 == 1 else round(180 + rng.uniform(0, 80), 1),
                    "start": stamp,
                    "end": end,
                }
            )
        if session_today:
            sessions.append(
                {
                    "day": day.isoformat(),
                    "session_type": "relaxation",
                    "duration_min": 12.0,
                    "start": f"{day.isoformat()}T21:10:00-06:00",
                }
            )
    domain: dict[str, object] = {
        "id": "heart",
        "n": present,
        "early": early,
        "days": [day.isoformat() for day in days],
        "title": "Heart rate",
        "caption": f"n {present} days in this window." + (" Early signal." if early else ""),
        "hr_min_bpm": hr_min,
        "hr_max_bpm": hr_max,
        "hr_avg_awake_bpm": hr_avg,
    }
    if extras and workouts:
        domain["workouts"] = workouts[-80:]
    if extras and sessions:
        domain["sessions"] = sessions[-80:]
    if extras and any(item is not None for item in curves):
        domain["hr_5_min"] = curves
        domain["hr_step_s"] = 300
    return domain


def _hub_domains(
    count: int,
    *,
    early: bool,
    drop: frozenset[int] = frozenset(),
    extras: bool = True,
) -> dict[str, object]:
    """The synthetic hub domains of one snapshot: sleep, night vitals, activity, and heart."""
    return {
        "sleep": _sleep_domain(count, early=early, drop=drop, extras=extras),
        "night_vitals": _night_vitals_domain(count, early=early, drop=drop, extras=extras),
        "activity": _activity_domain(count, early=early, drop=drop, extras=extras),
        "heart": _heart_domain(count, early=early, drop=drop, extras=extras),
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
            values.append(round(74.1 + drift + rng.uniform(-0.08, 0.08), 2))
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


def _lag_cell(
    predictor: str,
    outcome: str,
    lag: int,
    n: int,
    rho: float | None,
    early: bool,
) -> dict[str, object]:
    """One synthetic lag cell. p and q are present and never drawn."""
    return {
        "predictor": predictor,
        "outcome": outcome,
        "lag": lag,
        "n": n,
        "rho": rho,
        "p": 0.2,
        "q": 0.4,
        "early": early,
    }


def _lag_matrix_cells() -> list[dict[str, object]]:
    """A wide lag grid for the 2x2 and matrix previews.

    Seven predictors by seven outcomes, matching the reference card: Balance
    is a predictor and Stress is an outcome. Most pairs have lags 1 and 2,
    the strongest pairs also have lag 0, and a few lags are unpaired. Signs
    are mixed. Some cells are early, one n is below 5, and one rho is missing.
    """
    predictors = [
        "steps",
        "active_min",
        "sed_min",
        "stress_high_min",
        "recovery_high_min",
        "stress_bal",
        "nap_h",
    ]
    outcomes = ["hrv", "rhr_min", "temp", "readiness", "lat_min", "night_h", "stress_high_min"]
    holes = {("nap_h", "temp", 1), ("stress_bal", "readiness", 1), ("sed_min", "night_h", 2)}
    cells: dict[tuple[str, str, int], dict[str, object]] = {}
    for index, predictor in enumerate(predictors):
        for column, outcome in enumerate(outcomes):
            sign = 1.0 if (index + column) % 3 else -1.0
            rho = round(sign * min(0.18 + ((index * 3 + column) % 7) * 0.08, 0.86), 2)
            count = 18 - ((index + column) % 6)
            early = (index + column) % 5 == 0
            if (predictor, outcome, 1) not in holes:
                cells[(predictor, outcome, 1)] = _lag_cell(predictor, outcome, 1, count, rho, early)
            if (index + column) % 2 == 0 and (predictor, outcome, 2) not in holes:
                cells[(predictor, outcome, 2)] = _lag_cell(
                    predictor,
                    outcome,
                    2,
                    max(count - 2, 6),
                    round(rho * 0.6, 2),
                    early,
                )
            if index < 4 and column < 2:
                cells[(predictor, outcome, 0)] = _lag_cell(
                    predictor,
                    outcome,
                    0,
                    count,
                    round(rho * 0.45, 2),
                    False,
                )
    cells[("steps", "hrv", 1)] = _lag_cell("steps", "hrv", 1, 22, 0.74, False)
    cells[("nap_h", "night_h", 1)] = _lag_cell("nap_h", "night_h", 1, 4, 0.48, True)
    cells[("stress_high_min", "temp", 1)] = _lag_cell("stress_high_min", "temp", 1, 8, None, False)
    return list(cells.values())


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
            "source": "Oura profile",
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
        "domains": _hub_domains(count, early=early),
    }


def _gaps() -> dict[str, object]:
    """A 28-night snapshot with two missing nights in the line and the columns."""
    payload = _snapshot(quiet=False, stale=False, count=28, early=False)
    blocks = payload["blocks"]
    assert isinstance(blocks, list)
    line = dict(blocks[0])
    index = list(line["index"])
    index[4] = None
    index[11] = None
    line["index"] = index
    blocks[0] = line
    columns = dict(blocks[2])
    balance = list(columns["balance"])
    balance[6] = None
    balance[18] = None
    columns["balance"] = balance
    blocks[2] = columns
    payload["domains"] = _hub_domains(28, early=False, drop=frozenset({4, 11, 19}))
    return payload


def _num(value: float | None) -> float | None:
    """Round a library float for a stable fixture. None stays missing."""
    if value is None:
        return None
    return round(float(value), 4)


def _nums(values: list[float | None]) -> list[float | None]:
    return [_num(item) for item in values]


def _stress_pair(count: int) -> tuple[list[float | None], list[float | None]]:
    """Seeded stress and recovery minutes. Both are non-negative."""
    rng = random.Random(SEED + 170 + count)
    stress: list[float | None] = [round(rng.uniform(1.0, 180.0), 1) for _ in range(count)]
    recovery: list[float | None] = [round(rng.uniform(1.0, 240.0), 1) for _ in range(count)]
    return stress, recovery


def _mask_stress_gaps(
    stress: list[float | None],
    recovery: list[float | None],
    days: list[str],
    *,
    null_at: int | None,
    blank_monday: bool,
) -> None:
    """Drop the nights the fixture already marks missing."""
    if null_at is not None:
        stress[null_at] = None
        recovery[null_at] = None
    if blank_monday:
        for position, day in enumerate(days):
            if date.fromisoformat(day).weekday() == 0:
                stress[position] = None
                recovery[position] = None


def _frame_stress(
    stress_high: float | None,
    recovery: float | None,
) -> tuple[float | None, float | None, float | None, bool]:
    """Match the frame: a present stress minute makes the day usable.

    Balance is recovery minus stress, in minutes. There is no extra scale.
    """
    stress_ok = stress_high is not None
    if not stress_ok or stress_high is None:
        return None, None, None, False
    if recovery is None:
        return stress_high, None, None, True
    return stress_high, recovery, recovery - stress_high, True


def _stress_rows(
    days: list[str],
    stress: list[float | None],
    recovery: list[float | None],
) -> list[DayRow]:
    rows: list[DayRow] = []
    for day_text, high, restored in zip(days, stress, recovery, strict=True):
        kept_high, kept_recovery, balance, stress_ok = _frame_stress(high, restored)
        rows.append(
            DayRow(
                day=date.fromisoformat(day_text),
                night_h=None,
                bedtime_start=None,
                bedtime_end=None,
                lat_min=None,
                hrv=None,
                rhr_min=None,
                deep_h=None,
                rem_h=None,
                light_h=None,
                awake_h=None,
                naps=(),
                nap_h=0.0,
                total_h=None,
                target_h=0.0,
                readiness=None,
                temp=None,
                steps=None,
                active_min=None,
                sed_min=None,
                stress_high_min=kept_high,
                recovery_high_min=kept_recovery,
                stress_bal=balance,
                stress_ok=stress_ok,
                bed_min=None,
                wake_min=None,
                valid=False,
                complete=True,
                corrected=False,
            )
        )
    return rows


def _align_stress(
    days: list[str],
    measured: StressBalance,
) -> tuple[list[float | None], list[float | None], list[float | None]]:
    """Place the usable days back on the fixture window. A skipped day stays missing."""
    by_day = {
        day: (measured.stress_min[index], measured.recovery_min[index], measured.balance[index])
        for index, day in enumerate(measured.days)
    }
    stress: list[float | None] = []
    recovery: list[float | None] = []
    balance: list[float | None] = []
    for day_text in days:
        found = by_day.get(date.fromisoformat(day_text))
        if found is None:
            stress.append(None)
            recovery.append(None)
            balance.append(None)
            continue
        stress.append(found[0])
        recovery.append(found[1])
        balance.append(found[2])
    return stress, recovery, balance


def _regime(values: list[float | None]) -> dict[str, object] | None:
    """Map ``cusum_shift`` onto the day index. A missing night stays out of the series."""
    present_at: list[int] = []
    present: list[float] = []
    for index, item in enumerate(values):
        if item is None:
            continue
        present_at.append(index)
        present.append(float(item))
    shift = cusum_shift(present)
    if shift is None:
        return None
    direction, onset = shift
    return {"dir": direction, "i": present_at[onset]}


def _association_row(
    exposure: str,
    outcome: str,
    n_with: int,
    n_without: int,
    g: float,
    low: float,
    high: float,
    *,
    label: str | None = None,
) -> dict[str, object]:
    row: dict[str, object] = {
        "exposure": exposure,
        "outcome": outcome,
        "n_with": n_with,
        "n_without": n_without,
        "n": n_with + n_without,
        "g": g,
        "ci_low": low,
        "ci_high": high,
        "p": 0.12,
        "q": 0.24,
        "early": n_with < 5 or n_without < 5,
    }
    if label is not None:
        row["exposure_label"] = label
    return row


def _associations_snapshot(
    tests: list[dict[str, object]], *, verdict: str, caption: str
) -> dict[str, object]:
    """Return the normal snapshot with its forest block swapped for [tests]."""
    snapshot = _snapshot(quiet=False, stale=False, count=28, early=False)
    verdict_block = snapshot["verdict"]
    assert isinstance(verdict_block, dict)
    verdict_block["line"] = verdict
    blocks = snapshot["blocks"]
    assert isinstance(blocks, list)
    for block in blocks:
        if isinstance(block, dict) and block["id"] == "forest":
            block["tests"] = tests
            block["title"] = "Associations"
            block["caption"] = caption
            block["ci_level"] = FOREST_CI_LEVEL
    return snapshot


def _associations_long() -> dict[str, object]:
    """Long exposure names and machine outcome keys, as a live snapshot can send them."""
    tests = [
        _association_row(
            "Late or long nap", "lat_min", 9, 13, 0.46, 0.1, 0.8, label="Late or long nap"
        ),
        _association_row(
            "Steps above your median",
            "lat_min",
            12,
            10,
            -0.31,
            -0.7,
            0.08,
            label="Steps above your median",
        ),
        _association_row("Any nap", "stress_high_min", 11, 11, 0.22, -0.2, 0.6, label="Any nap"),
        _association_row(
            "Habit A late in the day",
            "stress_high_min",
            7,
            15,
            0.52,
            0.05,
            1.0,
            label="Habit A late in the day",
        ),
        _association_row("Habit B", "rhr_min", 8, 14, -0.18, -0.6, 0.3, label="Habit B"),
        _association_row(
            "Late or long nap", "night_h", 9, 13, -0.27, -0.7, 0.15, label="Late or long nap"
        ),
        _association_row("Any nap", "hrv", 11, 11, 0.12, -0.3, 0.5, label="Any nap"),
        _association_row(
            "Steps above your median",
            "temp",
            12,
            10,
            0.05,
            -0.35,
            0.45,
            label="Steps above your median",
        ),
        _association_row("Habit B", "readiness", 8, 14, 0.3, -0.1, 0.7, label="Habit B"),
    ]
    return _associations_snapshot(
        tests,
        verdict=(
            "Synthetic index moved with the band this week, and the weekly pattern held "
            "steady across most nights without a clear break."
        ),
        caption=(
            "Observed associations between daily exposures and outcomes over the last "
            "28 days. Early signal, an association and not a cause."
        ),
    )


def _associations_unusual() -> dict[str, object]:
    """Rows with no outcome name and no exposure label, plus one named outcome."""
    tests = [
        _association_row("habit-a", "", 9, 13, 0.4, 0.1, 0.7),
        _association_row("", "", 12, 10, -0.3, -0.7, 0.1),
        _association_row("habit-b", "lat_min", 8, 14, 0.2, -0.2, 0.6),
    ]
    return _associations_snapshot(
        tests,
        verdict="Synthetic index moved with the band.",
        caption="Observed associations between daily exposures and outcomes.",
    )


def _habit_label(exposure: str) -> str:
    letter = exposure.removeprefix("habit-")
    return f"Habit {letter.upper()}"


def _derived_blocks(
    count: int,
    *,
    early: bool,
    null_at: int | None,
    include_base: bool,
    with_labels: bool,
    with_total: bool,
    blank_monday: bool,
) -> list[dict[str, object]]:
    """Add the optional keys to a seeded snapshot. Existing builders stay untouched."""
    blocks = _blocks(count, early=early)
    days = [(date(2024, 6, 1) + timedelta(days=offset)).isoformat() for offset in range(count)]
    for block in blocks:
        if "days" in block:
            block["days"] = days
    line = dict(blocks[0])
    index = list(line["index"])
    assert all(isinstance(item, float) for item in index)
    typed_index: list[float | None] = [float(item) for item in index if isinstance(item, float)]
    if null_at is not None:
        typed_index[null_at] = None
    line["index"] = typed_index
    line["title"] = "Index"
    line["unit"] = "index"
    line["caption"] = f"n {count} nights in this window."
    line["ewma"] = _nums(aligned_ewma(typed_index))
    regime = _regime(typed_index)
    if regime is not None:
        line["regime"] = regime
    line["hold_low"] = PUSH_AT
    line["hold_high"] = RECOVER_AT
    adverse = [False] * len(typed_index)
    for position, value in enumerate(typed_index):
        if value is not None and PUSH_AT < value < RECOVER_AT:
            adverse[position] = True
            break
    line["modes"] = series_modes(typed_index, adverse)
    blocks[0] = line

    series_values = _wave(random.Random(SEED + 90 + count), count)
    typed_series: list[float | None] = list(series_values)
    if null_at is not None:
        typed_series[null_at] = None
    series_block: dict[str, object] = {
        "type": "line",
        "id": "series",
        "n": count,
        "early": early or count < 14,
        "days": days,
        "index": typed_series,
        "title": "Series",
        "unit": "index",
    }
    if include_base:
        band = base_band(typed_series, floor=FIXTURE_BASE_FLOOR)
        if band is not None:
            series_block["base_low"] = _num(band[0])
            series_block["base_high"] = _num(band[1])
    blocks.insert(1, series_block)

    scatter = dict(blocks[2])
    kilograms = list(scatter["kg"])
    typed_kg: list[float | None] = [float(item) if item is not None else None for item in kilograms]
    if null_at is not None:
        typed_kg[null_at] = None
    scatter["kg"] = typed_kg
    anchor = theil_sen_anchor(days, typed_kg)
    if anchor is not None:
        scatter["anchor_day"] = anchor[0]
        scatter["anchor_kg"] = _num(anchor[1])
    scatter["ci_level"] = WEIGHT_CI_LEVEL
    scatter["title"] = "Weight"
    scatter["unit"] = "kg"
    blocks[2] = scatter

    columns = dict(blocks[3])
    stress_high, recovery_high = _stress_pair(count)
    _mask_stress_gaps(
        stress_high,
        recovery_high,
        days,
        null_at=null_at,
        blank_monday=blank_monday,
    )
    measured = stress_balance(_stress_rows(days, stress_high, recovery_high))
    stress, recovery, typed_balance = _align_stress(days, measured)
    columns["balance"] = _nums(typed_balance)
    columns["stress_min"] = _nums(stress)
    columns["recovery_min"] = _nums(recovery)
    columns["cumulative"] = _nums(cumulative_sum(typed_balance))
    means, counts = weekday_mean_and_n(days, typed_balance)
    columns["weekday_mean"] = _nums(means)
    columns["weekday_n"] = counts
    columns["title"] = "Balance"
    columns["unit"] = "balance"
    blocks[3] = columns

    forest = dict(blocks[4])
    tests = [dict(item) for item in forest["tests"] if isinstance(item, dict)]
    if with_labels:
        for test in tests:
            exposure = test["exposure"]
            assert isinstance(exposure, str)
            test["exposure_label"] = _habit_label(exposure)
            test["outcome_label"] = "Index"
    forest["tests"] = tests
    forest["ci_level"] = FOREST_CI_LEVEL
    window = window_dates(days)
    if window is not None:
        forest["window_start"], forest["window_end"] = window
    forest["title"] = "Associations"
    blocks[4] = forest

    heatmap = dict(blocks[5])
    cells = [item for item in heatmap["cells"] if isinstance(item, dict)]
    labels: dict[str, str] = {}
    for cell in cells:
        for key in ("predictor", "outcome"):
            identifier = cell[key]
            assert isinstance(identifier, str)
            labels[identifier] = identifier.replace("_", " ")
    if with_labels:
        heatmap["labels"] = labels
    heatmap["window_days"] = count
    heatmap["title"] = "Lags"
    blocks[5] = heatmap

    stacked = dict(blocks[6])
    raw_series = [dict(item) for item in stacked["series"] if isinstance(item, dict)]
    value_rows: list[list[float | None]] = []
    for offset, item in enumerate(raw_series):
        values = [float(value) if value is not None else None for value in item["values"]]
        if null_at is not None:
            values[null_at] = None
        item["values"] = values
        if with_labels:
            item["label"] = f"Band {chr(ord('A') + offset)}"
            item["unit"] = "share"
        value_rows.append(values)
    stacked["series"] = raw_series
    if with_total:
        stacked["total"] = _nums(stacked_total(value_rows))
    stacked["ramp_order"] = [item["name"] for item in raw_series]
    stacked["title"] = "Bands"
    blocks[6] = stacked
    return blocks


def _derived_snapshot(
    count: int,
    *,
    early: bool,
    null_at: int | None,
    include_base: bool,
    with_labels: bool,
    with_total: bool,
    blank_monday: bool,
    ranges: dict[str, list[int]] | None,
) -> dict[str, object]:
    end = date(2024, 6, 1) + timedelta(days=count - 1)
    payload: dict[str, object] = {
        "schema_version": "1",
        "stale": False,
        "generated_at": end.isoformat() + "T08:00:00+00:00",
        "meta": {"slot": "weekday_morning", "quiet": False},
        "verdict": {"mode": "hold", "line": "Synthetic index moved with the band."},
        "blocks": _derived_blocks(
            count,
            early=early,
            null_at=null_at,
            include_base=include_base,
            with_labels=with_labels,
            with_total=with_total,
            blank_monday=blank_monday,
        ),
    }
    if ranges is not None:
        payload["ranges"] = ranges
    payload["domains"] = _hub_domains(
        count,
        early=early,
        drop=frozenset() if null_at is None else frozenset({null_at}),
        extras=include_base,
    )
    return payload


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
        "detail_gaps.json": _gaps(),
        "associations_long.json": _associations_long(),
        "associations_unusual.json": _associations_unusual(),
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
        "chart_lag_matrix.json": {
            "schema_version": "1",
            "stale": False,
            "meta": {"slot": "weekday_morning", "quiet": False},
            "verdict": {"mode": "hold", "line": "Synthetic index moved with the band."},
            "blocks": [
                {
                    "type": "heatmap",
                    "id": "lagmap",
                    "n": 28,
                    "early": True,
                    "cells": _lag_matrix_cells(),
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
        "detail_derived.json": _derived_snapshot(
            28,
            early=False,
            null_at=3,
            include_base=True,
            with_labels=True,
            with_total=True,
            blank_monday=False,
            ranges=None,
        ),
        "detail_derived_early.json": _derived_snapshot(
            9,
            early=True,
            null_at=None,
            include_base=True,
            with_labels=True,
            with_total=True,
            blank_monday=False,
            ranges=None,
        ),
        "detail_long_90.json": _derived_snapshot(
            90,
            early=False,
            null_at=None,
            include_base=True,
            with_labels=True,
            with_total=True,
            blank_monday=False,
            ranges={
                "fatigue": [7, 28, 90],
                "series": [7, 28, 90],
                "weight": [7, 28, 90],
                "stress_balance": [7, 28, 90],
                "bands": [7, 28, 90],
            },
        ),
        "detail_sparse.json": _derived_snapshot(
            28,
            early=False,
            null_at=None,
            include_base=False,
            with_labels=False,
            with_total=False,
            blank_monday=True,
            ranges=None,
        ),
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
