"""Synthetic tests for the deterministic brief engine.

Nothing here is a measurement. Targets of 8 hours are placeholders.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import pytest

from oura_lab.brief import BriefError, generate_brief, load_analytics
from oura_lab.brief.config import ANALYTICS_FILE_ENV, AnalyticsConfig, MadFloors
from oura_lab.brief.experiment import load_protocol, read_experiment
from oura_lab.brief.frame import (
    DayRow,
    Frame,
    Nap,
    build_frame,
    load_frame,
    open_warehouse,
)
from oura_lab.brief.indices import (
    Anomaly,
    compute_indices,
    cusum_shift,
    fatigue_values,
    median,
    robust_z,
    sample_sd,
    three_day_debt,
)
from oura_lab.brief.sleep import sleep_balance, sleep_regularity, stress_balance
from oura_lab.brief.verdict import decide_verdict
from oura_lab.config import ConfigError
from oura_lab.stats import ewma
from oura_lab.storage import SchemaError, connect, create_schema
from oura_lab.validate import DEFAULT_APP_METRICS, validate_document

TODAY = date(2024, 6, 20)
TOKYO = ZoneInfo("Asia/Tokyo")


def targets(
    *,
    weekday: float = 8.0,
    weekend: float = 8.0,
    correction: Path | None = None,
    protocol: Path | None = None,
) -> AnalyticsConfig:
    """Return placeholder targets."""
    return AnalyticsConfig(
        weekday_sleep_target_hours=weekday,
        weekend_sleep_target_hours=weekend,
        mad_floors=MadFloors(),
        protocol_path=protocol,
        correction_notes_path=correction,
    )


def night(
    day: date,
    hours: float,
    *,
    row_id: str | None = None,
    hrv: int | None = 50,
    rhr: int | None = 48,
    awake_s: int | None = 600,
    kind: str = "long_sleep",
    start: datetime | None = None,
    latency_s: int | None = 600,
) -> dict[str, object]:
    """Return one synthetic sleep row."""
    wake = datetime(day.year, day.month, day.day, 7, 0, tzinfo=UTC)
    bedtime = wake - timedelta(hours=hours) if start is None else start
    return {
        "id": day.isoformat() if row_id is None else row_id,
        "day": day,
        "type": kind,
        "bedtime_start": None if start is None and kind != "long_sleep" else bedtime.isoformat(),
        "bedtime_end": wake.isoformat(),
        "total_sleep_duration": int(round(hours * 3600)),
        "latency": latency_s,
        "average_hrv": hrv,
        "lowest_heart_rate": rhr,
        "deep_sleep_duration": 3600,
        "rem_sleep_duration": 3600,
        "light_sleep_duration": 3600,
        "awake_time": awake_s,
    }


def nap_row(
    start: datetime, hours: float, *, kind: str = "sleep", row_id: str
) -> dict[str, object]:
    """Return one synthetic nap row."""
    row = night(start.date(), hours, row_id=row_id, kind=kind, start=start)
    row["day"] = start.date()
    return row


def readiness(day: date, score: int | None = 80, temp: float | None = 0.0) -> dict[str, object]:
    """Return one synthetic readiness row."""
    return {"id": f"r-{day.isoformat()}", "day": day, "score": score, "temperature_deviation": temp}


def activity(
    day: date,
    *,
    steps: int | None = 4000,
    medium_s: int | None = 600,
    high_s: int | None = 600,
    sed_s: int | None = 1200,
) -> dict[str, object]:
    """Return one synthetic activity row."""
    return {
        "id": f"a-{day.isoformat()}",
        "day": day,
        "steps": steps,
        "medium_activity_time": medium_s,
        "high_activity_time": high_s,
        "sedentary_time": sed_s,
    }


def stress(
    day: date,
    *,
    high_s: int | None = 600,
    recovery_s: int | None = 1200,
    summary: str | None = "restored",
) -> dict[str, object]:
    """Return one synthetic stress row."""
    return {
        "id": f"t-{day.isoformat()}",
        "day": day,
        "stress_high": high_s,
        "recovery_high": recovery_s,
        "day_summary": summary,
    }


def frame_of(
    *,
    sleep: list[dict[str, object]] | None = None,
    ready: list[dict[str, object]] | None = None,
    active: list[dict[str, object]] | None = None,
    stressed: list[dict[str, object]] | None = None,
    setup: list[object] | None = None,
    config: AnalyticsConfig | None = None,
    today: date = TODAY,
    timezone: ZoneInfo | None = None,
) -> Frame:
    """Build a frame without opening DuckDB."""
    return build_frame(
        sleep=() if sleep is None else sleep,
        readiness=() if ready is None else ready,
        activity=() if active is None else active,
        stress=() if stressed is None else stressed,
        setup_values=() if setup is None else setup,
        analytics=targets() if config is None else config,
        timezone=ZoneInfo("UTC") if timezone is None else timezone,
        today=today,
    )


def day_row(
    day: date,
    *,
    total_h: float | None = 8.0,
    target_h: float = 8.0,
    night_h: float | None = 8.0,
    hrv: float | None = 50.0,
    rhr_min: float | None = 48.0,
    readiness_score: float | None = 80.0,
    temp: float | None = 0.0,
    valid: bool = True,
    complete: bool = True,
    naps: tuple[Nap, ...] = (),
    lat_min: float | None = 10.0,
    bed_min: float | None = None,
    wake_min: float | None = None,
    bedtime_start: datetime | None = None,
    bedtime_end: datetime | None = None,
    steps: int | None = None,
    active_min: float | None = None,
    sed_min: float | None = None,
    stress_high_min: float | None = None,
    recovery_high_min: float | None = None,
    stress_bal: float | None = None,
    stress_ok: bool = False,
) -> DayRow:
    """Return a valid-looking synthetic day."""
    return DayRow(
        day=day,
        night_h=night_h,
        bedtime_start=bedtime_start,
        bedtime_end=bedtime_end,
        lat_min=lat_min,
        hrv=hrv,
        rhr_min=rhr_min,
        deep_h=1.0,
        rem_h=1.0,
        light_h=1.0,
        awake_h=0.2,
        naps=naps,
        nap_h=sum(item.hours for item in naps),
        total_h=total_h,
        target_h=target_h,
        readiness=readiness_score,
        temp=temp,
        steps=steps,
        active_min=active_min,
        sed_min=sed_min,
        stress_high_min=stress_high_min,
        recovery_high_min=recovery_high_min,
        stress_bal=stress_bal,
        stress_ok=stress_ok,
        bed_min=bed_min,
        wake_min=wake_min,
        valid=valid,
        complete=complete,
        corrected=False,
    )


def write_analytics(path: Path, payload: dict[str, object] | None = None) -> Path:
    """Write a placeholder analytics file."""
    body = {
        "weekday_sleep_target_hours": 8.0,
        "weekend_sleep_target_hours": 8.0,
    }
    if payload is not None:
        body = payload
    path.write_text(json.dumps(body), encoding="utf-8")
    return path


def write_warehouse(
    path: Path,
    days: list[date],
    *,
    last: dict[str, object] | None = None,
    include_stress: bool = True,
) -> None:
    """Create a schema-backed warehouse of flat nights."""
    connection = connect(path)
    create_schema(connection)
    for index, day in enumerate(days):
        start = datetime(day.year, day.month, day.day, 23, 0, tzinfo=UTC) - timedelta(days=1)
        end = datetime(day.year, day.month, day.day, 7, 0, tzinfo=UTC)
        seconds = 8 * 3600
        hrv = 50
        rhr = 48
        score = 80
        temp = 0.0
        if last is not None and index == len(days) - 1:
            seconds = int(last.get("seconds", seconds))
            hrv = int(last.get("hrv", hrv))
            rhr = int(last.get("rhr", rhr))
            score = int(last.get("score", score))
            temp = float(last.get("temp", temp))
        connection.execute(
            """
            INSERT INTO sleep (
                id, day, type, bedtime_start, bedtime_end, total_sleep_duration,
                latency, average_hrv, lowest_heart_rate, awake_time,
                deep_sleep_duration, rem_sleep_duration, light_sleep_duration
            ) VALUES (?, ?, 'long_sleep', ?, ?, ?, 600, ?, ?, 600, 3600, 3600, 3600)
            """,
            [f"s{index}", day, start.isoformat(), end.isoformat(), seconds, hrv, rhr],
        )
        connection.execute(
            """
            INSERT INTO daily_readiness (id, day, score, temperature_deviation)
            VALUES (?, ?, ?, ?)
            """,
            [f"r{index}", day, score, temp],
        )
        connection.execute(
            """
            INSERT INTO daily_activity (
                id, day, steps, medium_activity_time, high_activity_time, sedentary_time
            ) VALUES (?, ?, 4000, 600, 600, 1200)
            """,
            [f"a{index}", day],
        )
        if include_stress:
            connection.execute(
                """
                INSERT INTO daily_stress (id, day, stress_high, recovery_high, day_summary)
                VALUES (?, ?, 0, 1200, 'restored')
                """,
                [f"t{index}", day],
            )
    connection.close()


def flat_days(count: int, start: date = date(2024, 6, 3)) -> list[date]:
    """Return ``count`` consecutive days from ``start``."""
    return [start + timedelta(days=offset) for offset in range(count)]


def test_analytics_file_requires_targets(tmp_path: Path) -> None:
    """A usable file loads targets, and a broken file names the problem."""
    path = write_analytics(tmp_path / "analytics.json")
    loaded = load_analytics({ANALYTICS_FILE_ENV: f"  {path}  "})
    assert loaded.weekday_sleep_target_hours == 8.0
    assert loaded.weekend_sleep_target_hours == 8.0
    assert loaded.mad_floors.hrv == 2.0
    assert loaded.protocol_path is None
    with pytest.raises(ConfigError, match="OURA_LAB_ANALYTICS_FILE is required"):
        load_analytics({})
    with pytest.raises(ConfigError, match="OURA_LAB_ANALYTICS_FILE is required"):
        load_analytics({ANALYTICS_FILE_ENV: "  "})
    with pytest.raises(ConfigError, match="analytics file is missing"):
        load_analytics({ANALYTICS_FILE_ENV: str(tmp_path / "missing.json")})


@pytest.mark.parametrize(
    ("payload", "match"),
    [
        ([], "analytics file must be a JSON object"),
        ({"weekday_sleep_target_hours": 8}, "missing weekend_sleep_target_hours"),
        ({"weekend_sleep_target_hours": 8}, "missing weekday_sleep_target_hours"),
        (
            {"weekday_sleep_target_hours": 8, "weekend_sleep_target_hours": 8, "extra": 1},
            "unknown key 'extra'",
        ),
        (
            {"weekday_sleep_target_hours": 0, "weekend_sleep_target_hours": 8},
            "weekday_sleep_target_hours must be a positive number",
        ),
        (
            {"weekday_sleep_target_hours": True, "weekend_sleep_target_hours": 8},
            "weekday_sleep_target_hours must be a number",
        ),
        (
            {"weekday_sleep_target_hours": 8, "weekend_sleep_target_hours": 8, "mad_floors": []},
            "mad_floors must be a JSON object",
        ),
        (
            {
                "weekday_sleep_target_hours": 8,
                "weekend_sleep_target_hours": 8,
                "mad_floors": {"nope": 1},
            },
            "mad_floors has unknown key 'nope'",
        ),
        (
            {
                "weekday_sleep_target_hours": 8,
                "weekend_sleep_target_hours": 8,
                "protocol_path": 3,
            },
            "protocol_path must be a string",
        ),
    ],
)
def test_analytics_file_rejects_bad_objects(
    tmp_path: Path,
    payload: object,
    match: str,
) -> None:
    """Bad analytics objects fail before a brief is built."""
    path = tmp_path / "analytics.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ConfigError, match=match):
        load_analytics({ANALYTICS_FILE_ENV: str(path)})


def test_analytics_floor_override_and_blank_paths(tmp_path: Path) -> None:
    """A partial floor override keeps the other defaults. Blank paths are omitted."""
    path = write_analytics(
        tmp_path / "analytics.json",
        {
            "weekday_sleep_target_hours": 7.5,
            "weekend_sleep_target_hours": 9,
            "mad_floors": {"hrv": 4},
            "protocol_path": "  ",
            "correction_notes_path": "",
        },
    )
    loaded = load_analytics({ANALYTICS_FILE_ENV: str(path)})
    assert loaded.weekday_sleep_target_hours == 7.5
    assert loaded.weekend_sleep_target_hours == 9.0
    assert loaded.mad_floors.hrv == 4.0
    assert loaded.mad_floors.temp == 0.2
    assert loaded.protocol_path is None
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(ConfigError, match="analytics file is not valid JSON"):
        load_analytics({ANALYTICS_FILE_ENV: str(broken)})
    from oura_lab.brief.config import _parse_analytics

    with pytest.raises(ConfigError, match="keys must be strings"):
        _parse_analytics({1: 8, "weekday_sleep_target_hours": 8, "weekend_sleep_target_hours": 8})


def test_unreadable_analytics_file(tmp_path: Path) -> None:
    """A file that cannot be read is an error and does not echo the path."""
    path = write_analytics(tmp_path / "analytics.json")
    path.chmod(0)
    try:
        with pytest.raises(ConfigError, match="cannot read the analytics file") as caught:
            load_analytics({ANALYTICS_FILE_ENV: str(path)})
        assert str(path) not in str(caught.value)
    finally:
        path.chmod(0o644)


def test_frame_keeps_the_longest_night_and_marks_short_nights_invalid() -> None:
    """A short night is invalid, and the longer of two long sleeps is kept."""
    day = date(2024, 6, 4)
    built = frame_of(
        sleep=[
            night(day, 2.5, row_id="short"),
            night(date(2024, 6, 5), 4.0, row_id="a", hrv=11),
            night(date(2024, 6, 5), 6.0, row_id="b", hrv=22),
            night(date(2024, 6, 6), 5.0, row_id="c", hrv=11),
            night(date(2024, 6, 6), 5.0, row_id="d", hrv=22),
        ]
    )
    by_day = {row.day: row for row in built.rows}
    assert by_day[day].valid is False
    assert by_day[day].night_h == pytest.approx(2.5)
    assert by_day[date(2024, 6, 5)].hrv == 22
    assert by_day[date(2024, 6, 5)].night_h == pytest.approx(6.0)
    assert by_day[date(2024, 6, 6)].hrv == 11
    assert day not in {row.day for row in built.valid_rows}


def test_setup_date_excludes_that_day_and_uses_the_earliest() -> None:
    """A night on the setup date is invalid. A later night is valid."""
    built = frame_of(
        sleep=[night(date(2024, 6, 2), 7.0), night(date(2024, 6, 3), 7.0)],
        setup=["2024-06-02T10:00:00+00:00", "2024-06-04T00:00:00Z"],
    )
    assert built.setup_date == date(2024, 6, 2)
    by_day = {row.day: row for row in built.rows}
    assert by_day[date(2024, 6, 2)].valid is False
    assert by_day[date(2024, 6, 3)].valid is True
    with pytest.raises(BriefError, match="set_up_at"):
        frame_of(sleep=[night(date(2024, 6, 3), 7.0)], setup=["not-a-time"])


def test_naps_use_the_start_hour_window_and_the_start_date() -> None:
    """Naps inside 08:00-20:00 of at least 0.1 h attach to the start date."""
    day = date(2024, 6, 4)
    rows = [
        night(day, 7.0),
        nap_row(datetime(2024, 6, 4, 8, 0, tzinfo=UTC), 0.1, row_id="edge"),
        nap_row(datetime(2024, 6, 4, 15, 30, tzinfo=UTC), 1.0, row_id="ok"),
        nap_row(datetime(2024, 6, 4, 18, 0, tzinfo=UTC), 0.2, row_id="late", kind="late_nap"),
        nap_row(datetime(2024, 6, 4, 7, 59, tzinfo=UTC), 1.0, row_id="early"),
        nap_row(datetime(2024, 6, 4, 20, 0, tzinfo=UTC), 1.0, row_id="late-hour"),
        nap_row(datetime(2024, 6, 4, 12, 0, tzinfo=UTC), 0.09, row_id="tiny"),
        nap_row(datetime(2024, 6, 1, 12, 0, tzinfo=UTC), 1.0, row_id="orphan"),
    ]
    built = frame_of(sleep=rows)
    stored = {row.day: row for row in built.rows}[day]
    assert [item.start_h for item in stored.naps] == pytest.approx([8.0, 15.5, 18.0])
    assert stored.nap_h == pytest.approx(1.3)
    assert stored.total_h == pytest.approx(stored.night_h + stored.nap_h)
    assert date(2024, 6, 1) not in {row.day for row in built.rows}


def test_missing_activity_and_stress_stay_missing_and_zero_steps_are_a_quirk() -> None:
    """Missing joins stay missing. A steps value of 0 does not become activity."""
    day = date(2024, 6, 4)
    today = date(2024, 6, 5)
    built = frame_of(
        sleep=[night(day, 7.0), night(today, 7.0)],
        ready=[
            readiness(day, score=None, temp=None),
            readiness(date(2024, 6, 1), 70, 0.1),
            readiness(date(2024, 6, 2), 70, 0.0),
        ],
        active=[
            activity(day, steps=0, medium_s=600, high_s=600, sed_s=600),
            activity(date(2024, 6, 3), steps=1000, medium_s=None, high_s=600, sed_s=600),
            activity(date(2024, 6, 7), steps=None),
            activity(today, steps=5000),
        ],
        stressed=[
            stress(day, summary=None),
            stress(date(2024, 6, 3), high_s=0, recovery_s=60, summary="restored"),
            stress(date(2024, 6, 2), high_s=600, recovery_s=None, summary="restored"),
            stress(today, summary="restored"),
        ],
        today=today,
    )
    by_day = {row.day: row for row in built.rows}
    assert by_day[day].readiness is None
    assert by_day[day].temp is None
    assert by_day[day].active_min is None
    assert by_day[day].sed_min is None
    assert by_day[day].stress_ok is False
    assert by_day[day].stress_high_min is None
    assert by_day[date(2024, 6, 3)].active_min is None
    assert by_day[date(2024, 6, 3)].sed_min == pytest.approx(10.0)
    assert by_day[date(2024, 6, 3)].stress_ok is True
    assert by_day[date(2024, 6, 3)].stress_high_min == 0.0
    assert by_day[date(2024, 6, 3)].stress_bal == pytest.approx(1.0)
    assert by_day[date(2024, 6, 2)].stress_ok is True
    assert by_day[date(2024, 6, 2)].stress_bal is None
    assert by_day[today].complete is False
    assert by_day[today].active_min is None
    assert by_day[today].stress_ok is False
    assert by_day[today].valid is True
    assert by_day[date(2024, 6, 1)].night_h is None
    assert by_day[date(2024, 6, 1)].total_h is None
    assert by_day[date(2024, 6, 1)].valid is False


def test_weekend_target_and_bedtime_minutes() -> None:
    """Saturday uses the weekend target. Bedtime is minutes after 18:00."""
    sunday = date(2024, 6, 9)
    monday = date(2024, 6, 10)
    built = frame_of(
        sleep=[night(sunday, 7.0), night(monday, 7.0)],
        config=targets(weekday=7.5, weekend=9.0),
    )
    by_day = {row.day: row for row in built.rows}
    assert by_day[sunday].target_h == 9.0
    assert by_day[monday].target_h == 7.5
    assert by_day[monday].bed_min == pytest.approx((24 * 60 - 18 * 60) % 1440)
    assert by_day[monday].wake_min == pytest.approx(7 * 60)
    assert by_day[monday].lat_min == pytest.approx(10.0)
    assert by_day[monday].deep_h == pytest.approx(1.0)


def test_correction_moves_capped_awake_time_into_the_night(tmp_path: Path) -> None:
    """Correction hours move from awake time into the night, capped by awake time."""
    notes = tmp_path / "notes.json"
    notes.write_text(
        json.dumps(
            [
                {"day": "2024-06-04", "hours": 0.25},
                {"day": "2024-06-04", "hours": 0.25},
                {"day": "2024-06-05", "hours": 5},
                {"day": "2024-06-01", "hours": 1},
            ]
        ),
        encoding="utf-8",
    )
    built = frame_of(
        sleep=[
            night(date(2024, 6, 4), 6.0, awake_s=3600),
            night(date(2024, 6, 5), 2.5, awake_s=1800),
            night(date(2024, 6, 6), 6.0, awake_s=None),
        ],
        config=targets(correction=notes),
    )
    by_day = {row.day: row for row in built.rows}
    assert by_day[date(2024, 6, 4)].corrected is True
    assert by_day[date(2024, 6, 4)].night_h == pytest.approx(6.5)
    assert by_day[date(2024, 6, 4)].awake_h == pytest.approx(0.5)
    assert by_day[date(2024, 6, 5)].night_h == pytest.approx(3.0)
    assert by_day[date(2024, 6, 5)].valid is True
    assert by_day[date(2024, 6, 6)].corrected is False
    missing = tmp_path / "absent.json"
    with pytest.raises(ConfigError, match="sleep correction file is missing"):
        frame_of(sleep=[night(date(2024, 6, 4), 6.0)], config=targets(correction=missing))


@pytest.mark.parametrize(
    ("payload", "match"),
    [
        ({"day": "2024-06-04"}, "must be a list"),
        ([{"hours": 1}], "needs day and hours"),
        ([{"day": "2024-06-04", "hours": 1, "extra": 1}], "unknown key"),
        (["nope"], "must be an object"),
        ([{"day": "June", "hours": 1}], "day must be a date"),
        ([{"day": "2024-06-04", "hours": -1}], "zero or greater"),
        ([{"day": "2024-06-04", "hours": True}], "must be a number"),
    ],
)
def test_correction_file_rejects_bad_entries(
    tmp_path: Path,
    payload: object,
    match: str,
) -> None:
    """A bad correction file fails closed."""
    path = tmp_path / "notes.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ConfigError, match=match):
        frame_of(sleep=[night(date(2024, 6, 4), 6.0)], config=targets(correction=path))


def test_frame_rejects_bad_warehouse_values() -> None:
    """A missing day or a bad number fails instead of becoming zero."""
    with pytest.raises(BriefError, match="sleep day is missing"):
        frame_of(sleep=[{"id": "x", "day": None, "type": "long_sleep"}])
    with pytest.raises(BriefError, match="not a valid date"):
        frame_of(sleep=[{"id": "x", "day": "nope", "type": "long_sleep"}])
    with pytest.raises(BriefError, match="average_hrv"):
        frame_of(sleep=[{**night(date(2024, 6, 4), 7.0), "average_hrv": "high"}])
    with pytest.raises(BriefError, match="steps"):
        frame_of(
            sleep=[night(date(2024, 6, 4), 7.0)],
            active=[activity(date(2024, 6, 4), steps=True)],  # type: ignore[arg-type]
        )
    with pytest.raises(BriefError, match="day_summary"):
        frame_of(
            sleep=[night(date(2024, 6, 4), 7.0)],
            stressed=[stress(date(2024, 6, 4), summary=1)],  # type: ignore[arg-type]
        )
    with pytest.raises(BriefError, match="bedtime_start"):
        frame_of(sleep=[{**night(date(2024, 6, 4), 7.0), "bedtime_start": "nope"}])
    parsed = frame_of(
        sleep=[
            {
                **night(date(2024, 6, 4), 7.0),
                "day": datetime(2024, 6, 4, 8, 0),
                "bedtime_start": "",
            }
        ]
    )
    assert parsed.rows[0].day == date(2024, 6, 4)
    assert parsed.rows[0].bedtime_start is None


def test_load_frame_reads_the_real_schema_and_stays_read_only(tmp_path: Path) -> None:
    """Column names match the warehouse, and a read does not change the file."""
    database = tmp_path / "oura.duckdb"
    day = date(2024, 6, 4)
    connection = connect(database)
    create_schema(connection)
    connection.execute(
        """
        INSERT INTO sleep (
            id, day, type, bedtime_start, bedtime_end, total_sleep_duration,
            latency, average_hrv, lowest_heart_rate, awake_time,
            deep_sleep_duration, rem_sleep_duration, light_sleep_duration
        ) VALUES ('s1', ?, 'long_sleep', ?, ?, 27000, 900, 40, 47, 1800, 3600, 7200, 10800)
        """,
        [day, "2024-06-03T22:30:00+00:00", "2024-06-04T06:15:00+00:00"],
    )
    connection.execute(
        """
        INSERT INTO ring_configuration (id, set_up_at) VALUES ('ring', NULL)
        """
    )
    connection.close()
    before = database.read_bytes()
    opened = open_warehouse(database)
    try:
        built = load_frame(opened, targets(), timezone=ZoneInfo("UTC"), today=TODAY)
    finally:
        opened.close()
    assert database.read_bytes() == before
    assert not Path(str(database) + ".wal").exists()
    row = built.rows[0]
    assert row.night_h == pytest.approx(7.5)
    assert row.lat_min == pytest.approx(15.0)
    assert row.hrv == 40
    assert row.bed_min == pytest.approx(270.0)
    assert row.wake_min == pytest.approx(375.0)
    assert row.rem_h == pytest.approx(2.0)
    assert built.setup_date is None
    assert row.valid is True


def test_warehouse_open_and_schema_errors(tmp_path: Path) -> None:
    """A missing file, a bad file, and a missing column fail closed."""
    missing = tmp_path / "oura.duckdb"
    with pytest.raises(BriefError, match="warehouse database is missing"):
        open_warehouse(missing)
    assert not missing.exists()
    garbage = tmp_path / "bad.duckdb"
    garbage.write_bytes(b"this is not a database")
    with pytest.raises(BriefError, match="warehouse database cannot be opened"):
        open_warehouse(garbage)
    incomplete = tmp_path / "partial.duckdb"
    connection = duckdb.connect(str(incomplete))
    connection.execute("CREATE TABLE sleep (id VARCHAR, day DATE)")
    connection.close()
    opened = open_warehouse(incomplete)
    try:
        with pytest.raises(SchemaError, match="sleep"):
            load_frame(opened, targets(), timezone=ZoneInfo("UTC"), today=TODAY)
    finally:
        opened.close()


def test_robust_z_and_debt_have_known_values() -> None:
    """Median and MAD match a hand-computed series, and missing stays missing."""
    values = [10.0, None, 20.0, 30.0, 40.0, 50.0]
    present = [10.0, 20.0, 30.0, 40.0, 50.0]
    center = median(present)
    scale = max(1.4826 * median([abs(item - center) for item in present]), 2.0)
    scored = robust_z(values, floor=2.0)
    assert scored[1] is None
    assert scored[0] == pytest.approx((10.0 - center) / scale)
    assert robust_z([None, None], floor=2.0) == (None, None)
    assert robust_z([10.0, 20.0, 30.0, 40.0, 50.0], floor=20.0)[4] == pytest.approx(1.0)
    assert three_day_debt([6.0, 7.0, 9.0], [8.0, 8.0, 8.0]) == pytest.approx((2.0, 1.5, 1.0))
    assert three_day_debt([None, 7.0], [8.0, 8.0])[0] is None
    with pytest.raises(BriefError, match="same length"):
        three_day_debt([1.0], [1.0, 2.0])
    with pytest.raises(BriefError, match="positive"):
        robust_z([1.0], floor=0.0)
    with pytest.raises(BriefError, match="empty"):
        median([])
    assert sample_sd([1.0]) == 0.0


def test_fatigue_averages_the_present_components_and_clips_debt() -> None:
    """A planted low HRV z and high resting z raise fatigue. Debt is clipped."""
    scored = fatigue_values([-1.0], [2.0], [0.5], [0.2], [1.5])
    assert scored[0] == pytest.approx(0.76)
    without_temp = fatigue_values([-1.0], [2.0], [None], [0.2], [1.5])
    assert without_temp[0] == pytest.approx(0.825)
    assert fatigue_values([None], [None], [None], [None], [0.0])[0] == pytest.approx(-0.5)
    assert fatigue_values([None], [None], [None], [None], [10.0])[0] == pytest.approx(3.0)
    assert fatigue_values([None], [None], [None], [None], [None])[0] is None
    with pytest.raises(BriefError, match="same length"):
        fatigue_values([1.0], [1.0], [1.0], [1.0], [])


def test_cusum_fires_on_a_level_shift_and_stays_quiet_when_short() -> None:
    """A step of known onset is detected. Fewer than 7 values return no regime."""
    up = cusum_shift([0.0] * 7 + [3.0] * 7)
    down = cusum_shift([3.0] * 7 + [0.0] * 7)
    assert up == ("up", 7)
    assert down == ("down", 7)
    assert cusum_shift([0.0] * 6) is None
    assert cusum_shift([0.0] * 8) is None
    assert cusum_shift([1.0, 2.0, 3.0]) is None


def test_anomalies_use_a_strict_threshold_and_the_adverse_direction() -> None:
    """Absolute z above 2 is an anomaly. Low HRV is adverse and high HRV is not."""
    rows = [day_row(date(2024, 6, 3) + timedelta(days=offset), hrv=50.0) for offset in range(9)]
    rows.append(day_row(date(2024, 6, 12), hrv=10.0, rhr_min=80.0, readiness_score=40.0, temp=1.0))
    indices = compute_indices(rows, MadFloors())
    last = [item for item in indices.anomalies if item.index == len(rows) - 1]
    by_metric = {item.metric: item for item in last}
    assert by_metric["hrv"].adv is True
    assert by_metric["hrv"].z < -2
    assert by_metric["rhr_min"].adv is True
    assert by_metric["temp"].adv is True
    assert by_metric["readiness"].adv is True
    flat = compute_indices(
        [day_row(date(2024, 6, 3) + timedelta(days=i)) for i in range(8)], MadFloors()
    )
    assert flat.anomalies == ()
    assert flat.regime is None
    assert flat.fatigue[-1] == pytest.approx(-0.1)
    assert flat.ewma == ewma(flat.fatigue, 0.4).values
    high = [day_row(date(2024, 6, 3) + timedelta(days=i), hrv=50.0) for i in range(9)]
    high.append(day_row(date(2024, 6, 12), hrv=90.0))
    favorable = compute_indices(high, MadFloors())
    hrv_hit = next(item for item in favorable.anomalies if item.metric == "hrv")
    assert hrv_hit.adv is False
    assert abs(hrv_hit.z) > 2
    empty = day_row(
        date(2024, 6, 3), total_h=None, hrv=None, rhr_min=None, readiness_score=None, temp=None
    )
    with pytest.raises(BriefError, match="fatigue index is missing"):
        compute_indices([empty], MadFloors())


def test_verdict_thresholds_at_the_boundaries() -> None:
    """Recover, push, and hold switch on the documented cuts."""
    quiet = decide_verdict(
        fatigue=0.0,
        last_z={},
        debt3=0.0,
        last_anomalies=(),
        regime=None,
        strong_finding=False,
    )
    assert quiet.mode == "hold"
    assert quiet.quiet is True
    assert quiet.line == "Hold: your indicators are inside your baseline."
    assert (
        decide_verdict(
            fatigue=0.75, last_z={}, debt3=0.0, last_anomalies=(), regime=None, strong_finding=False
        ).mode
        == "recover"
    )
    assert (
        decide_verdict(
            fatigue=0.749,
            last_z={},
            debt3=0.0,
            last_anomalies=(),
            regime=None,
            strong_finding=False,
        ).mode
        == "hold"
    )
    assert (
        decide_verdict(
            fatigue=-0.5, last_z={}, debt3=0.0, last_anomalies=(), regime=None, strong_finding=False
        ).mode
        == "push"
    )
    assert (
        decide_verdict(
            fatigue=-0.499,
            last_z={},
            debt3=0.0,
            last_anomalies=(),
            regime=None,
            strong_finding=False,
        ).mode
        == "hold"
    )
    adverse = Anomaly("hrv", 0, date(2024, 6, 4), -2.1, True)
    other = Anomaly("hrv", 0, date(2024, 6, 4), 2.1, False)
    assert (
        decide_verdict(
            fatigue=-1.0,
            last_z={"hrv": -2.1},
            debt3=0.0,
            last_anomalies=(adverse,),
            regime=None,
            strong_finding=False,
        ).mode
        == "recover"
    )
    held = decide_verdict(
        fatigue=0.0,
        last_z={"hrv": 2.1},
        debt3=0.0,
        last_anomalies=(other,),
        regime=None,
        strong_finding=False,
    )
    assert held.mode == "hold"
    assert held.quiet is False
    from oura_lab.brief.indices import Regime

    with_regime = decide_verdict(
        fatigue=0.0,
        last_z={},
        debt3=0.0,
        last_anomalies=(),
        regime=Regime("up", 1, date(2024, 6, 4)),
        strong_finding=False,
    )
    assert with_regime.quiet is False
    strong = decide_verdict(
        fatigue=0.0, last_z={}, debt3=0.0, last_anomalies=(), regime=None, strong_finding=True
    )
    assert strong.quiet is False


def test_verdict_line_orders_drivers_and_stays_within_140_characters() -> None:
    """At most two drivers appear, larger magnitude first, and the line fits."""
    decision = decide_verdict(
        fatigue=0.0,
        last_z={"hrv": -1.5, "rhr_min": 2.0, "temp": 1.2, "readiness": None},
        debt3=2.5,
        last_anomalies=(),
        regime=None,
        strong_finding=False,
    )
    assert decision.line.startswith("Hold: sleep debt of 2.5")
    assert "resting heart rate 2.0" in decision.line
    assert "temperature" not in decision.line
    assert len(decision.line) <= 140
    assert decision.cited == (2.5, 2.0)
    huge = decide_verdict(
        fatigue=1.0,
        last_z={"hrv": -1e200},
        debt3=10.0,
        last_anomalies=(),
        regime=None,
        strong_finding=False,
    )
    assert len(huge.line) <= 140
    assert huge.cited == ()
    assert huge.mode == "recover"
    readiness = decide_verdict(
        fatigue=0.0,
        last_z={"readiness": -1.5},
        debt3=0.0,
        last_anomalies=(),
        regime=None,
        strong_finding=False,
    )
    assert "readiness 1.5 deviations below your baseline" in readiness.line


def test_sleep_balance_and_regularity_match_a_known_week() -> None:
    """A short weekday and a long weekend produce the expected cumulative gap."""
    rows = [
        day_row(date(2024, 6, 3), total_h=7.0, target_h=8.0),
        day_row(date(2024, 6, 4), total_h=7.95, target_h=8.0),
        day_row(date(2024, 6, 8), total_h=10.0, target_h=8.0),
        day_row(date(2024, 6, 9), total_h=9.0, target_h=8.0),
        day_row(date(2024, 6, 10), total_h=None, target_h=8.0),
    ]
    balance = sleep_balance(rows)
    assert balance.gap_h[0] == pytest.approx(-1.0)
    assert balance.cumulative_h[:4] == pytest.approx((-1.0, -1.05, 0.95, 1.95))
    assert balance.cumulative_h[4] is None
    assert balance.weekday_net_h == pytest.approx(-1.05)
    assert balance.weekend_net_h == pytest.approx(3.0)
    assert balance.weekday_met == 1
    assert balance.weekend_met == 2
    assert balance.weekday_nights == 3
    weekday = day_row(
        date(2024, 6, 4),
        bed_min=240.0,
        wake_min=360.0,
        bedtime_start=datetime(2024, 6, 3, 22, 0, tzinfo=UTC),
        bedtime_end=datetime(2024, 6, 4, 6, 0, tzinfo=UTC),
    )
    weekend = day_row(
        date(2024, 6, 9),
        bed_min=360.0,
        wake_min=480.0,
        bedtime_start=datetime(2024, 6, 9, 0, 0, tzinfo=UTC),
        bedtime_end=datetime(2024, 6, 9, 8, 0, tzinfo=UTC),
    )
    regular = sleep_regularity([weekday, weekend])
    assert regular.days == (date(2024, 6, 4), date(2024, 6, 9))
    assert regular.social_jet_lag_min == pytest.approx(120.0)
    assert regular.bed_sd_min == pytest.approx(sample_sd([240.0, 360.0]))
    lone = sleep_regularity([weekday])
    assert lone.days == (date(2024, 6, 4),)
    assert lone.bed_sd_min is None
    assert lone.bed_median_min == pytest.approx(240.0)
    assert lone.social_jet_lag_min is None
    mixed = day_row(
        date(2024, 6, 5),
        bed_min=240.0,
        bedtime_start=datetime(2024, 6, 4, 22, 0),
        bedtime_end=datetime(2024, 6, 5, 6, 0, tzinfo=UTC),
    )
    assert sleep_regularity([mixed]).social_jet_lag_min is None
    stressed = stress_balance(
        [
            day_row(date(2024, 6, 3), stress_ok=False, stress_high_min=10.0),
            day_row(
                date(2024, 6, 4),
                stress_ok=True,
                stress_high_min=10.0,
                recovery_high_min=25.0,
                stress_bal=15.0,
            ),
        ]
    )
    assert stressed.days == (date(2024, 6, 4),)
    assert stressed.balance == (15.0,)


def _protocol(tmp_path: Path, **overrides: object) -> Path:
    payload: dict[str, object] = {
        "id": "nap-window",
        "title": "Afternoon rest",
        "protocol": "A short nap inside a fixed hour window.",
        "start": "2024-06-05",
        "end": "2024-06-08",
        "adherence": {
            "start_from_hour": 13,
            "start_to_hour": 16,
            "min_h": 0.2,
            "max_h": 1.0,
        },
    }
    payload.update(overrides)
    path = tmp_path / "protocol.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_experiment_readout_is_generic_over_the_adherence_window(tmp_path: Path) -> None:
    """In-window naps are adherent. Status follows the clock, not the title."""
    protocol = load_protocol(_protocol(tmp_path, note="Synthetic note."))
    rows = [
        day_row(
            date(2024, 6, 4),
            lat_min=10.0,
            night_h=7.0,
            naps=(Nap(12.0, 0.4),),
        ),
        day_row(date(2024, 6, 5), lat_min=12.0, night_h=7.5, naps=(Nap(14.0, 0.5), Nap(18.0, 0.3))),
        day_row(date(2024, 6, 6), lat_min=11.0, night_h=7.2, naps=(Nap(18.0, 0.5),)),
        day_row(date(2024, 6, 7), lat_min=13.0, night_h=7.1),
    ]
    for offset in range(5):
        rows.append(day_row(date(2024, 6, 8) + timedelta(days=offset), lat_min=20.0, night_h=8.0))
    built = Frame(rows=tuple(rows), valid_rows=tuple(rows), setup_date=None)
    active = read_experiment(protocol, built, date(2024, 6, 8))
    assert active.status == "active"
    assert active.day_index == 4
    assert active.span == 4
    by_day = {item.day: item for item in active.slots}
    assert by_day[date(2024, 6, 5)].adherence == "ok"
    assert by_day[date(2024, 6, 5)].lat_min == pytest.approx(11.0)
    assert by_day[date(2024, 6, 6)].adherence == "outside"
    assert by_day[date(2024, 6, 7)].adherence == "none"
    assert by_day[date(2024, 6, 8)].adherence is None
    assert active.pre_naps == 1
    assert active.adherent == 1
    assert active.tracked == 3
    assert active.baseline_lat_min == pytest.approx(11.0)
    assert active.review == date(2024, 6, 9)
    pending = read_experiment(protocol, built, date(2024, 6, 1))
    assert pending.status == "pending"
    assert pending.day_index == 0
    assert all(item.adherence is None for item in pending.slots)
    ended = read_experiment(protocol, built, date(2024, 6, 9))
    assert ended.status == "ended"
    assert ended.day_index == 4
    assert ended.eval_lat_min is None
    baseline = day_row(date(2024, 6, 5), lat_min=10.0, night_h=7.0)
    later = [
        day_row(date(2024, 6, 6) + timedelta(days=offset), lat_min=20.0, night_h=8.0)
        for offset in range(5)
    ]
    sample = Frame(
        rows=tuple([baseline, *later]), valid_rows=tuple([baseline, *later]), setup_date=None
    )
    scored = read_experiment(replace(protocol, end=date(2024, 6, 10)), sample, date(2024, 6, 20))
    assert scored.status == "ended"
    assert scored.eval_lat_min == pytest.approx(20.0)
    assert scored.eval_night_h == pytest.approx(8.0)
    short = read_experiment(
        protocol,
        Frame(rows=tuple(rows[:4]), valid_rows=tuple(rows[:4]), setup_date=None),
        date(2024, 6, 9),
    )
    assert short.eval_lat_min is None


@pytest.mark.parametrize(
    ("overrides", "match"),
    [
        ({"id": "  "}, "id must be a non-empty string"),
        ({"end": "2024-06-01"}, "end is before start"),
        ({"note": ""}, "note must be a non-empty string"),
        ({"extra": 1}, "unknown key"),
        ({"adherence": []}, "adherence must be a JSON object"),
        (
            {"adherence": {"start_from_hour": 16, "start_to_hour": 13, "min_h": 0.2, "max_h": 1}},
            "window inside 0 to 24",
        ),
        (
            {"adherence": {"start_from_hour": 13, "start_to_hour": 16, "min_h": -1, "max_h": 1}},
            "duration bounds",
        ),
        ({"start": "nope"}, "must be a date"),
    ],
)
def test_protocol_rejects_a_bad_file(
    tmp_path: Path,
    overrides: dict[str, object],
    match: str,
) -> None:
    """Protocol errors name the field and do not echo a host path."""
    path = _protocol(tmp_path, **overrides)
    with pytest.raises(ConfigError, match=match) as caught:
        load_protocol(path)
    assert str(tmp_path) not in str(caught.value)
    with pytest.raises(ConfigError, match="experiment protocol file is missing"):
        load_protocol(tmp_path / "missing.json")


def test_protocol_file_must_be_json(tmp_path: Path) -> None:
    """Invalid JSON and a non-object document fail."""
    path = tmp_path / "protocol.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid JSON"):
        load_protocol(path)
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(ConfigError, match="must be a JSON object"):
        load_protocol(path)


def _brief_env(tmp_path: Path, database_days: list[date]) -> dict[str, str]:
    data = tmp_path / "data"
    data.mkdir()
    write_warehouse(data / "oura.duckdb", database_days)
    analytics = write_analytics(tmp_path / "analytics.json")
    return {
        "OURA_DATA_DIR": str(data),
        "OURA_TIMEZONE": "UTC",
        ANALYTICS_FILE_ENV: str(analytics),
    }


def test_flat_brief_is_quiet_and_passes_the_validator(tmp_path: Path) -> None:
    """Five identical nights are a hold, one chat line, and an early signal."""
    days = flat_days(5)
    env = _brief_env(tmp_path, days)
    document = generate_brief(
        Path(env["OURA_DATA_DIR"]) / "oura.duckdb",
        ZoneInfo("UTC"),
        load_analytics(env),
        now=datetime(2024, 6, 10, 12, 0, tzinfo=UTC),
    )
    result = validate_document(document)
    assert result.ok, [issue.message for issue in result.issues]
    meta = document["meta"]
    assert isinstance(meta, dict)
    assert meta == {"slot": "weekday_morning", "quiet": True}
    verdict = document["verdict"]
    assert isinstance(verdict, dict)
    assert verdict["mode"] == "hold"
    assert document["angles"] == []
    assert document["candidates"] == []
    chat = document["chat"]
    assert isinstance(chat, list)
    assert chat == [verdict["line"]]
    registry = document["registry"]
    assert isinstance(registry, list)
    fatigue = next(item for item in registry if isinstance(item, dict) and item["id"] == "fatigue")
    assert fatigue["n"] == 5
    assert fatigue["early"] is True
    assert fatigue["metric"] == "fatigue_index"
    blocks = document["c"]
    assert isinstance(blocks, list)
    ids = [item["id"] for item in blocks if isinstance(item, dict)]
    assert ids == [
        "fatigue",
        "zlines",
        "stress_balance",
        "sleep_goal",
        "regularity",
        "forecast",
        "forest",
        "lagmap",
    ]
    regularity = next(
        item for item in blocks if isinstance(item, dict) and item["id"] == "regularity"
    )
    assert regularity["days"] == [day.isoformat() for day in days]
    bed_min = regularity["bed_min"]
    wake_min = regularity["wake_min"]
    assert isinstance(bed_min, list)
    assert isinstance(wake_min, list)
    assert len(bed_min) == len(days)
    assert len(wake_min) == len(days)
    encoded = json.dumps(document)
    assert "\u2014" not in encoded
    assert "\u2013" not in encoded
    _assert_no_app_keys(document)


def test_sixteen_nights_clear_the_early_flag(tmp_path: Path) -> None:
    """A series of 16 valid nights may set early to false. Stress follows its own n."""
    days = flat_days(16)
    env = _brief_env(tmp_path, days)
    document = generate_brief(
        Path(env["OURA_DATA_DIR"]) / "oura.duckdb",
        ZoneInfo("UTC"),
        load_analytics(env),
        now=datetime(2024, 6, 22, 15, 0, tzinfo=UTC),
    )
    assert validate_document(document).ok
    meta = document["meta"]
    assert isinstance(meta, dict)
    assert meta["slot"] == "weekend"
    registry = document["registry"]
    assert isinstance(registry, list)
    for item in registry:
        assert isinstance(item, dict)
        if item["id"] == "fatigue":
            assert item["n"] == 16
            assert item["early"] is False
        if item["id"] == "stress_balance":
            assert item["early"] is False


def test_adverse_last_night_recovers_and_a_favorable_night_pushes(tmp_path: Path) -> None:
    """A planted adverse night is recover. A favorable anomaly is push and not quiet."""
    days = flat_days(8)
    recover_dir = tmp_path / "recover"
    push_dir = tmp_path / "push"
    recover_dir.mkdir()
    push_dir.mkdir()
    write_warehouse(
        recover_dir / "oura.duckdb",
        days,
        last={"hrv": 10, "rhr": 80, "score": 40, "temp": 1.0, "seconds": 4 * 3600},
    )
    write_warehouse(
        push_dir / "oura.duckdb",
        days,
        last={"hrv": 90, "rhr": 30, "score": 95, "temp": -0.2, "seconds": 10 * 3600},
    )
    analytics = load_analytics(
        {ANALYTICS_FILE_ENV: str(write_analytics(tmp_path / "analytics.json"))}
    )
    moment = datetime(2024, 6, 12, 13, 0, tzinfo=UTC)
    recovered = generate_brief(recover_dir / "oura.duckdb", ZoneInfo("UTC"), analytics, now=moment)
    pushed = generate_brief(push_dir / "oura.duckdb", ZoneInfo("UTC"), analytics, now=moment)
    assert validate_document(recovered).ok
    assert validate_document(pushed).ok
    recover_verdict = recovered["verdict"]
    push_verdict = pushed["verdict"]
    assert isinstance(recover_verdict, dict)
    assert isinstance(push_verdict, dict)
    assert recover_verdict["mode"] == "recover"
    assert "HRV" in str(recover_verdict["line"])
    assert len(str(recover_verdict["line"])) <= 140
    assert push_verdict["mode"] == "push"
    push_meta = pushed["meta"]
    assert isinstance(push_meta, dict)
    assert push_meta["quiet"] is False
    assert push_meta["slot"] == "weekday_evening"
    chat = pushed["chat"]
    assert isinstance(chat, list)
    assert len(chat) == 2
    pushed_candidates = pushed["candidates"]
    assert isinstance(pushed_candidates, list)
    assert pushed_candidates
    top = pushed_candidates[0]
    assert isinstance(top, dict)
    assert chat[1] == top["summary"]
    assert "caused" not in str(chat[1])


def test_slot_uses_the_configured_timezone(tmp_path: Path) -> None:
    """13:00 local is evening, and a weekend stays weekend at any hour."""
    days = flat_days(5)
    env = _brief_env(tmp_path, days)
    database = Path(env["OURA_DATA_DIR"]) / "oura.duckdb"
    analytics = load_analytics(env)
    morning = generate_brief(
        database,
        TOKYO,
        analytics,
        now=datetime(2024, 6, 10, 3, 30, tzinfo=UTC),
    )
    evening = generate_brief(
        database,
        TOKYO,
        analytics,
        now=datetime(2024, 6, 10, 4, 0, tzinfo=UTC),
    )
    sunday = generate_brief(
        database,
        ZoneInfo("UTC"),
        analytics,
        now=datetime(2024, 6, 9, 23, 0, tzinfo=UTC),
    )
    morning_meta = morning["meta"]
    evening_meta = evening["meta"]
    sunday_meta = sunday["meta"]
    assert isinstance(morning_meta, dict)
    assert isinstance(evening_meta, dict)
    assert isinstance(sunday_meta, dict)
    assert morning_meta["slot"] == "weekday_morning"
    assert evening_meta["slot"] == "weekday_evening"
    assert sunday_meta["slot"] == "weekend"
    with pytest.raises(BriefError, match="timezone-aware"):
        generate_brief(database, ZoneInfo("UTC"), analytics, now=datetime(2024, 6, 10, 12, 0))
    with pytest.raises(BriefError, match="fewer than 5 valid nights"):
        short = tmp_path / "short"
        short.mkdir()
        write_warehouse(short / "oura.duckdb", flat_days(4))
        generate_brief(
            short / "oura.duckdb", ZoneInfo("UTC"), analytics, now=datetime(2024, 6, 10, tzinfo=UTC)
        )


def test_active_experiment_adds_a_second_line_when_the_day_is_not_quiet(tmp_path: Path) -> None:
    """A quiet day stays one line. A push day cites the active experiment."""
    days = flat_days(8)
    data = tmp_path / "data"
    data.mkdir()
    write_warehouse(
        data / "oura.duckdb",
        days,
        last={"hrv": 54, "rhr": 48, "score": 80, "temp": 0.0, "seconds": 8 * 3600},
    )
    protocol = _protocol(
        tmp_path,
        start="2024-06-05",
        end="2024-06-12",
    )
    analytics_path = write_analytics(
        tmp_path / "analytics.json",
        {
            "weekday_sleep_target_hours": 8.0,
            "weekend_sleep_target_hours": 8.0,
            "protocol_path": str(protocol),
        },
    )
    analytics = load_analytics({ANALYTICS_FILE_ENV: str(analytics_path)})
    moment = datetime(2024, 6, 12, 15, 0, tzinfo=UTC)
    document = generate_brief(data / "oura.duckdb", ZoneInfo("UTC"), analytics, now=moment)
    assert validate_document(document).ok
    chat = document["chat"]
    assert isinstance(chat, list)
    assert chat[1] == "An experiment is active, day 8 of 8."
    registry = document["registry"]
    assert isinstance(registry, list)
    experiment = next(
        item for item in registry if isinstance(item, dict) and item["id"] == "experiment"
    )
    assert experiment["early"] is True
    assert experiment["cls"] == "experiment"
    blocks = document["c"]
    assert isinstance(blocks, list)
    block = next(item for item in blocks if isinstance(item, dict) and item["id"] == "experiment")
    assert block["status"] == "active"
    assert block["day"] == 8
    assert block["of"] == 8
    flat = tmp_path / "flat"
    flat.mkdir()
    write_warehouse(flat / "oura.duckdb", flat_days(5))
    quiet = generate_brief(
        flat / "oura.duckdb",
        ZoneInfo("UTC"),
        analytics,
        now=datetime(2024, 6, 12, 15, 0, tzinfo=UTC),
    )
    quiet_chat = quiet["chat"]
    assert isinstance(quiet_chat, list)
    assert len(quiet_chat) == 1
    missing = write_analytics(
        tmp_path / "missing-protocol.json",
        {
            "weekday_sleep_target_hours": 8.0,
            "weekend_sleep_target_hours": 8.0,
            "protocol_path": str(tmp_path / "nope.json"),
        },
    )
    with pytest.raises(ConfigError, match="experiment protocol file is missing"):
        generate_brief(
            flat / "oura.duckdb",
            ZoneInfo("UTC"),
            load_analytics({ANALYTICS_FILE_ENV: str(missing)}),
            now=datetime(2024, 6, 12, tzinfo=UTC),
        )


def test_brief_command_writes_a_valid_file_and_does_not_need_secrets(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The command is read-only, idempotent, and exits 0 when the brief is valid."""
    env = _brief_env(tmp_path, flat_days(5))
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("OURA_CLIENT_ID", raising=False)
    monkeypatch.delenv("OURA_CLIENT_SECRET", raising=False)
    database = Path(env["OURA_DATA_DIR"]) / "oura.duckdb"
    before = database.read_bytes()
    out = tmp_path / "out" / "brief.json"
    out.parent.mkdir()
    from oura_lab.cli import main

    assert main(["brief", "--out", str(out)]) == 0
    assert capsys.readouterr().out.strip() == "ok"
    assert database.read_bytes() == before
    assert not Path(str(database) + ".wal").exists()
    first = out.read_text(encoding="utf-8")
    assert validate_document(json.loads(first)).ok
    assert main(["brief", "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == first


def test_brief_command_exit_codes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Configuration, the warehouse, and a failed validation use distinct codes."""
    from oura_lab.cli import main

    monkeypatch.delenv("OURA_DATA_DIR", raising=False)
    assert main(["brief", "--out", str(tmp_path / "brief.json")]) == 2
    assert "OURA_DATA_DIR is required" in capsys.readouterr().err
    env = _brief_env(tmp_path, flat_days(4))
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    assert main(["brief", "--out", str(tmp_path / "brief.json")]) == 3
    assert "fewer than 5 valid nights" in capsys.readouterr().err
    monkeypatch.setenv(ANALYTICS_FILE_ENV, str(tmp_path / "missing.json"))
    assert main(["brief", "--out", str(tmp_path / "brief.json")]) == 2
    assert "analytics file is missing" in capsys.readouterr().err
    out_dir = tmp_path / "directory"
    out_dir.mkdir()
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    database = Path(env["OURA_DATA_DIR"]) / "oura.duckdb"
    database.unlink()
    write_warehouse(database, flat_days(5))
    assert main(["brief", "--out", str(out_dir)]) == 2
    assert "cannot write the brief file" in capsys.readouterr().err

    def invalid(*args: object, **kwargs: object) -> dict[str, object]:
        return {"meta": {}}

    monkeypatch.setattr("oura_lab.cli.generate_brief", invalid)
    target = tmp_path / "invalid.json"
    assert main(["brief", "--out", str(target)]) == 1
    assert target.is_file()
    assert capsys.readouterr().err.strip() != ""


def test_more_frame_edges_and_a_level_shift(tmp_path: Path) -> None:
    """Null durations, naive timestamps, and a fatigue shift are handled."""
    day = date(2024, 6, 4)
    longer = night(day, 6.0, row_id="real")
    empty = {**night(day, 5.0, row_id="empty"), "total_sleep_duration": None}
    later_empty = {**night(day, 7.0, row_id="later"), "total_sleep_duration": None}
    nap_blank = {
        **nap_row(datetime(2024, 6, 4, 12, 0, tzinfo=UTC), 1.0, row_id="blank"),
        "bedtime_start": None,
    }
    nap_open = {
        **nap_row(datetime(2024, 6, 4, 13, 0, tzinfo=UTC), 1.0, row_id="open"),
        "total_sleep_duration": None,
    }
    built = frame_of(
        sleep=[
            empty,
            longer,
            later_empty,
            nap_blank,
            nap_open,
            {
                **night(date(2024, 6, 5), 7.0),
                "bedtime_start": datetime(2024, 6, 4, 23, 0),
                "bedtime_end": None,
            },
        ]
    )
    by_day = {row.day: row for row in built.rows}
    assert by_day[day].hrv == 50
    assert by_day[day].night_h == pytest.approx(6.0)
    with pytest.raises(BriefError, match="average_hrv"):
        frame_of(sleep=[{**night(date(2024, 6, 6), 7.0), "average_hrv": float("nan")}])
    with pytest.raises(BriefError, match="bedtime_start"):
        frame_of(sleep=[{**night(date(2024, 6, 6), 7.0), "bedtime_start": 5}])
    notes = tmp_path / "notes.json"
    notes.write_text(json.dumps([{"day": 1, "hours": 1}]), encoding="utf-8")
    with pytest.raises(ConfigError, match="day must be a date"):
        frame_of(sleep=[night(day, 6.0)], config=targets(correction=notes))
    with pytest.raises(BriefError, match="positive"):
        robust_z([1.0, 2.0], floor=True)  # type: ignore[arg-type]
    no_bed = day_row(date(2024, 6, 3), bed_min=None, bedtime_start=None, bedtime_end=None)
    assert sleep_regularity([no_bed]).bed_median_min is None
    negative = day_row(
        date(2024, 6, 4),
        bed_min=100.0,
        bedtime_start=datetime(2024, 6, 4, 8, 0, tzinfo=UTC),
        bedtime_end=datetime(2024, 6, 4, 6, 0, tzinfo=UTC),
    )
    assert sleep_regularity([negative]).social_jet_lag_min is None


def test_level_shift_is_recorded_and_a_stressless_brief_omits_that_chart(tmp_path: Path) -> None:
    """A planted fatigue jump records a regime. Days without stress omit the chart."""
    days = flat_days(16)
    data = tmp_path / "data"
    data.mkdir()
    write_warehouse(data / "oura.duckdb", days, include_stress=False)
    analytics = load_analytics(
        {ANALYTICS_FILE_ENV: str(write_analytics(tmp_path / "analytics.json"))}
    )
    quiet = generate_brief(
        data / "oura.duckdb",
        ZoneInfo("UTC"),
        analytics,
        now=datetime(2024, 6, 22, 12, 0, tzinfo=UTC),
    )
    registry = quiet["registry"]
    assert isinstance(registry, list)
    assert all(not (isinstance(item, dict) and item["id"] == "stress_balance") for item in registry)
    shift = tmp_path / "shift"
    shift.mkdir()
    connection = connect(shift / "oura.duckdb")
    create_schema(connection)
    for index, day in enumerate(days):
        hard = index >= 8
        start = datetime(day.year, day.month, day.day, 23, 0, tzinfo=UTC) - timedelta(days=1)
        end = datetime(day.year, day.month, day.day, 7, 0, tzinfo=UTC)
        connection.execute(
            """
            INSERT INTO sleep (
                id, day, type, bedtime_start, bedtime_end, total_sleep_duration,
                latency, average_hrv, lowest_heart_rate, awake_time
            ) VALUES (?, ?, 'long_sleep', ?, ?, ?, 600, ?, ?, 600)
            """,
            [
                f"s{index}",
                day,
                start.isoformat(),
                end.isoformat(),
                4 * 3600 if hard else 8 * 3600,
                20 if hard else 60,
                70 if hard else 45,
            ],
        )
        connection.execute(
            """
            INSERT INTO daily_readiness (id, day, score, temperature_deviation)
            VALUES (?, ?, ?, ?)
            """,
            [f"r{index}", day, 50 if hard else 85, 0.8 if hard else 0.0],
        )
        connection.execute(
            "INSERT INTO daily_activity (id, day, steps) VALUES (?, ?, 3000)",
            [f"a{index}", day],
        )
    connection.close()
    shifted = generate_brief(
        shift / "oura.duckdb",
        ZoneInfo("UTC"),
        analytics,
        now=datetime(2024, 6, 22, 12, 0, tzinfo=UTC),
    )
    assert validate_document(shifted).ok
    blocks = shifted["c"]
    assert isinstance(blocks, list)
    fatigue = next(item for item in blocks if isinstance(item, dict) and item["id"] == "fatigue")
    assert isinstance(fatigue["regime"], dict)


def test_protocol_note_is_copied_and_bad_fields_fail(tmp_path: Path) -> None:
    """A note is published. Missing and mistyped protocol fields fail."""
    path = _protocol(tmp_path, note="Synthetic note.")
    days = flat_days(8)
    data = tmp_path / "data"
    data.mkdir()
    write_warehouse(
        data / "oura.duckdb",
        days,
        last={"hrv": 90, "rhr": 30, "score": 95, "temp": -0.2, "seconds": 10 * 3600},
    )
    analytics = load_analytics(
        {
            ANALYTICS_FILE_ENV: str(
                write_analytics(
                    tmp_path / "analytics.json",
                    {
                        "weekday_sleep_target_hours": 8.0,
                        "weekend_sleep_target_hours": 8.0,
                        "protocol_path": str(path),
                    },
                )
            )
        }
    )
    document = generate_brief(
        data / "oura.duckdb",
        ZoneInfo("UTC"),
        analytics,
        now=datetime(2024, 6, 12, 15, 0, tzinfo=UTC),
    )
    blocks = document["c"]
    assert isinstance(blocks, list)
    experiment = next(
        item for item in blocks if isinstance(item, dict) and item["id"] == "experiment"
    )
    assert experiment["note"] == "Synthetic note."
    missing_title = {
        "id": "nap-window",
        "protocol": "A short nap inside a fixed hour window.",
        "start": "2024-06-05",
        "end": "2024-06-08",
        "adherence": {"start_from_hour": 13, "start_to_hour": 16, "min_h": 0.2, "max_h": 1},
    }
    (tmp_path / "title.json").write_text(json.dumps(missing_title), encoding="utf-8")
    with pytest.raises(ConfigError, match="missing title"):
        load_protocol(tmp_path / "title.json")
    missing_bound = {
        "id": "nap-window",
        "title": "Afternoon rest",
        "protocol": "A short nap inside a fixed hour window.",
        "start": "2024-06-05",
        "end": "2024-06-08",
        "adherence": {"start_to_hour": 16, "min_h": 0.2, "max_h": 1},
    }
    (tmp_path / "bound.json").write_text(json.dumps(missing_bound), encoding="utf-8")
    with pytest.raises(ConfigError, match="missing start_from_hour"):
        load_protocol(tmp_path / "bound.json")
    bad_hour = {
        "id": "nap-window",
        "title": "Afternoon rest",
        "protocol": "A short nap inside a fixed hour window.",
        "start": True,
        "end": "2024-06-08",
        "adherence": {"start_from_hour": True, "start_to_hour": 16, "min_h": 0.2, "max_h": 1},
    }
    (tmp_path / "hour.json").write_text(json.dumps(bad_hour), encoding="utf-8")
    with pytest.raises(ConfigError, match="must be a date"):
        load_protocol(tmp_path / "hour.json")
    bool_hour = {
        "id": "nap-window",
        "title": "Afternoon rest",
        "protocol": "A short nap inside a fixed hour window.",
        "start": "2024-06-05",
        "end": "2024-06-08",
        "adherence": {"start_from_hour": True, "start_to_hour": 16, "min_h": 0.2, "max_h": 1},
    }
    (tmp_path / "bool.json").write_text(json.dumps(bool_hour), encoding="utf-8")
    with pytest.raises(ConfigError, match="start_from_hour must be a number"):
        load_protocol(tmp_path / "bool.json")
    from oura_lab.brief.experiment import _parse_protocol

    weird: dict[object, object] = {
        "id": "nap-window",
        "title": "Afternoon rest",
        "protocol": "A short nap inside a fixed hour window.",
        "start": "2024-06-05",
        "end": "2024-06-08",
        1: "x",
        "adherence": {
            "start_from_hour": float("nan"),
            "start_to_hour": 16,
            "min_h": 0.2,
            "max_h": 1,
        },
    }
    with pytest.raises(ConfigError, match="keys must be strings"):
        _parse_protocol(weird)
    finite = dict(weird)
    del finite[1]
    with pytest.raises(ConfigError, match="finite"):
        _parse_protocol(finite)
    none_lat = day_row(date(2024, 6, 5), lat_min=None, night_h=7.0)
    sample = Frame(rows=(none_lat,), valid_rows=(none_lat,), setup_date=None)
    readout = read_experiment(load_protocol(path), sample, date(2024, 6, 1))
    assert readout.baseline_lat_min is None


def test_brief_command_reports_protocol_and_validation_failures(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A bad protocol exits 2, and a document that cannot be checked exits 2."""
    from oura_lab.cli import main
    from oura_lab.validate import DocumentError

    env = _brief_env(tmp_path, flat_days(5))
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    analytics = write_analytics(
        tmp_path / "with-protocol.json",
        {
            "weekday_sleep_target_hours": 8.0,
            "weekend_sleep_target_hours": 8.0,
            "protocol_path": str(tmp_path / "missing-protocol.json"),
        },
    )
    monkeypatch.setenv(ANALYTICS_FILE_ENV, str(analytics))
    assert main(["brief", "--out", str(tmp_path / "out.json")]) == 2
    assert "experiment protocol file is missing" in capsys.readouterr().err

    monkeypatch.setenv(ANALYTICS_FILE_ENV, env[ANALYTICS_FILE_ENV])

    def not_a_number(*args: object, **kwargs: object) -> dict[str, object]:
        return {"meta": {"slot": "weekday_morning", "quiet": True}, "nan": float("nan")}

    monkeypatch.setattr("oura_lab.cli.generate_brief", not_a_number)
    assert main(["brief", "--out", str(tmp_path / "nan.json")]) == 2
    assert "cannot write the brief file" in capsys.readouterr().err

    def fine(*args: object, **kwargs: object) -> dict[str, object]:
        return {"meta": {"slot": "weekday_morning", "quiet": True}}

    monkeypatch.setattr("oura_lab.cli.generate_brief", fine)

    def broken(path: Path, **kwargs: object) -> object:
        raise DocumentError("cannot read the brief file")

    monkeypatch.setattr("oura_lab.cli.validate_file", broken)
    assert main(["brief", "--out", str(tmp_path / "checked.json")]) == 2
    assert "cannot read the brief file" in capsys.readouterr().err


def test_brief_help_includes_an_example() -> None:
    """Subcommand help includes a copyable example."""
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-m", "oura_lab", "brief", "--help"],
        check=False,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 0
    assert "oura-lab brief --out <brief.json>" in result.stdout


def _assert_no_app_keys(value: object) -> None:
    banned = {name.casefold() for name in DEFAULT_APP_METRICS}
    if isinstance(value, dict):
        for key, item in value.items():
            assert str(key).casefold() not in banned
            _assert_no_app_keys(item)
    elif isinstance(value, list):
        for item in value:
            _assert_no_app_keys(item)
