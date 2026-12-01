"""Synthetic tests for brief forecasts, effects, and candidate ranking.

Targets of 8 hours and names such as Habit A are placeholders.
"""

from __future__ import annotations

import csv
import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from tests.test_brief import day_row, targets, write_warehouse

from oura_lab.brief import generate_brief, load_analytics
from oura_lab.brief.candidates import (
    Draft,
    Shown,
    build_drafts,
    load_shown,
    novelty_of,
    rank_candidates,
)
from oura_lab.brief.config import ANALYTICS_FILE_ENV, CycleStep, ScheduledCycle
from oura_lab.brief.cycle import read_cycle
from oura_lab.brief.effects import TagRow, adjusted_q, habit_tests, lag_tests, load_tags
from oura_lab.brief.forecasts import build_forecasts, write_forecast_log
from oura_lab.brief.frame import BriefError, DayRow, Nap, open_warehouse
from oura_lab.brief.indices import compute_indices
from oura_lab.brief.weight import WeightPoint, load_weight_log, merge_weight
from oura_lab.config import ConfigError
from oura_lab.storage import connect, create_schema
from oura_lab.validate import validate_document

START = date(2024, 6, 3)
ZONE = ZoneInfo("UTC")


def days(count: int, start: date = START) -> list[date]:
    """Return consecutive placeholder days."""
    return [start + timedelta(days=offset) for offset in range(count)]


def flat_rows(count: int, *, latency: dict[date, float] | None = None) -> list[DayRow]:
    """Return valid complete nights. ``latency`` overrides sleep latency."""
    rows = []
    for day in days(count):
        lat = 10.0 if latency is None else latency.get(day, 10.0)
        rows.append(day_row(day, lat_min=lat, steps=4000, active_min=20.0, sed_min=30.0))
    return rows


def analytics_path(path: Path, extra: dict[str, object] | None = None) -> Path:
    """Write a placeholder analytics file."""
    body: dict[str, object] = {
        "weekday_sleep_target_hours": 8.0,
        "weekend_sleep_target_hours": 8.0,
    }
    if extra:
        body.update(extra)
    path.write_text(json.dumps(body), encoding="utf-8")
    return path


def test_adjusted_q_follows_the_step_up_rule() -> None:
    """q is the running minimum of p * m / k, and a gap stays missing."""
    found = adjusted_q([0.01, None, 0.04, 0.5])
    assert found[1] is None
    assert found[0] == pytest.approx(0.03)
    assert found[2] == pytest.approx(0.06)
    assert found[3] == pytest.approx(0.5)
    assert adjusted_q([]) == []


def test_inference_config_keys_and_rejections(tmp_path: Path) -> None:
    """New keys load, and an unknown key is still rejected."""
    path = analytics_path(
        tmp_path / "analytics.json",
        {
            "late_habit_hour": 16,
            "long_nap_hours": 1.25,
            "tag_names": {"tag_habit_a": "Habit A"},
            "sensitive_tag_codes": ["tag_custom_private_1"],
            "late_window_codes": ["tag_habit_a"],
            "scheduled_cycle": {
                "weekday": 0,
                "hour": 9,
                "steps": [{"from": "2024-01-01", "amount": 1}],
                "tag_code": "tag_generic_marker",
                "comment_pattern": "marker",
            },
            "named_periods": [{"id": "period_a", "end": "2024-06-10"}],
            "usable_variance": False,
            "forecast_log_path": " ",
        },
    )
    loaded = load_analytics({ANALYTICS_FILE_ENV: str(path)})
    assert loaded.late_habit_hour == 16
    assert loaded.long_nap_hours == 1.25
    assert loaded.tag_names["tag_habit_a"] == "Habit A"
    assert loaded.sensitive_tag_codes == ("tag_custom_private_1",)
    assert loaded.scheduled_cycle is not None
    assert loaded.scheduled_cycle.steps[0].amount == 1.0
    assert loaded.named_periods[0].id == "period_a"
    assert loaded.usable_variance is False
    assert loaded.forecast_log_path is None
    defaults = load_analytics({ANALYTICS_FILE_ENV: str(analytics_path(tmp_path / "plain.json"))})
    assert defaults.late_habit_hour == 15
    assert defaults.long_nap_hours == 0.75
    bad = [
        ({"late_habit_hour": 24}, "late_habit_hour must be from 0 to 23"),
        ({"tag_names": {"tag_habit_a": ""}}, "tag_names"),
        ({"scheduled_cycle": {"weekday": 1}}, "scheduled_cycle needs"),
        ({"named_periods": [{"id": "period_a"}]}, "named period needs"),
        ({"usable_variance": "no"}, "usable_variance must be a boolean"),
        ({"sensitive_tag_codes": [1]}, "sensitive_tag_codes"),
    ]
    for extra, match in bad:
        target = analytics_path(tmp_path / "bad.json", extra)
        with pytest.raises(ConfigError, match=match):
            load_analytics({ANALYTICS_FILE_ENV: str(target)})


def test_flat_forecast_matches_the_naive_mean_and_saturday_uses_weekends() -> None:
    """A flat series does not beat a claim it cannot earn, and Saturday uses weekends."""
    short = build_forecasts(flat_rows(5), targets(), early_below=14)
    assert short.readiness is None
    assert short.hrv is None
    assert short.total_h is not None
    long_rows = flat_rows(10)
    fans = build_forecasts(long_rows, targets(), early_below=14)
    assert fans.readiness is not None
    assert fans.readiness.mae <= fans.readiness.mae_naive + 1e-9
    assert fans.readiness.n == 10
    weekend_rows = []
    for day in days(12):
        total = 9.0 if day.weekday() >= 5 else 7.0
        weekend_rows.append(day_row(day, total_h=total, night_h=total))
    sleep = build_forecasts(weekend_rows, targets(), early_below=14)
    assert sleep.total_h is not None
    saturday = sleep.total_h.points[0]
    assert saturday.day.weekday() == 5
    assert saturday.yhat == pytest.approx(9.0)
    assert saturday.target_h == pytest.approx(8.0)
    assert saturday.p_goal is not None


def test_forecast_log_replaces_the_same_target_and_metric(tmp_path: Path) -> None:
    """A second call keeps one row per target day and metric and refreshes made_at."""
    fans = build_forecasts(flat_rows(8), targets(), early_below=14)
    path = tmp_path / "forecast.csv"
    first = datetime(2024, 6, 20, 8, 0, tzinfo=UTC)
    second = datetime(2024, 6, 21, 8, 0, tzinfo=UTC)
    write_forecast_log(path, fans, made_at=first, timezone=ZONE)
    write_forecast_log(path, fans, made_at=second, timezone=ZONE)
    with path.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    keys = [(row["target_day"], row["metric"]) for row in rows]
    assert len(keys) == len(set(keys))
    assert keys
    assert all(row["made_at"] == second.isoformat() for row in rows)
    assert {row["method"] for row in rows} <= {"ewma_selected_alpha", "day_type_mean"}
    assert all(row["yhat"] for row in rows)
    broken = tmp_path / "broken.csv"
    broken.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(BriefError, match="forecast log is not usable"):
        write_forecast_log(broken, fans, made_at=second, timezone=ZONE)


def test_planted_habit_is_found_and_a_null_is_not_strong() -> None:
    """A large latency shift is a positive effect. A flat outcome is not strong."""
    count = 20
    high = {days(count)[index + 1] for index in range(0, count - 1, 2)}
    latency = {day: 40.0 if day in high else 5.0 for day in days(count)}
    rows = flat_rows(count, latency=latency)
    tags = [
        TagRow(
            code="tag_habit_a",
            start=datetime(day.year, day.month, day.day, 12, 0, tzinfo=UTC),
            comment=None,
        )
        for index, day in enumerate(days(count - 1))
        if index % 2 == 0
    ]
    config = replace(targets(), tag_names={"tag_habit_a": "Habit A"})
    found = habit_tests(rows, tags, config, early_below=14)
    planted = next(
        item for item in found if item.exposure == "Habit A" and item.outcome == "lat_min"
    )
    assert planted.g > 0
    assert planted.n_with >= 4
    assert planted.n_without >= 4
    assert planted.q < 0.2
    assert planted.strong
    null_rows = flat_rows(count)
    nulls = habit_tests(null_rows, tags, config, early_below=14)
    assert nulls
    assert all(not item.strong for item in nulls)
    assert all(item.q >= 0.2 for item in nulls)


def test_sensitive_code_is_pooled_and_a_late_window_is_separate() -> None:
    """A private code is never the published name. A late hour adds a second exposure."""
    count = 16
    rows = flat_rows(count, latency={day: 30.0 for day in days(count)})
    tags = []
    for index, day in enumerate(days(count)):
        if index < 4:
            hour = 11
            code = "tag_custom_private_1"
        elif index < 8:
            hour = 16
            code = "tag_habit_a"
        else:
            hour = 10
            code = "tag_habit_a"
        tags.append(
            TagRow(
                code=code,
                start=datetime(day.year, day.month, day.day, hour, 0, tzinfo=UTC),
                comment=None,
            )
        )
    config = replace(
        targets(),
        tag_names={"tag_habit_a": "Habit A"},
        sensitive_tag_codes=("tag_custom_private_1",),
        late_window_codes=("tag_habit_a", "tag_custom_private_1"),
    )
    found = habit_tests(rows, tags, config, early_below=14)
    names = {item.exposure for item in found}
    assert "Private habit" in names
    assert "Late Habit A" in names
    assert "tag_custom_private_1" not in names
    blob = " ".join(names)
    assert "tag_custom_private_1" not in blob


def test_lag_1_is_recovered_and_a_constant_series_is_not() -> None:
    """Steps aligned with the next night are a lag-1 result, not a lag-2 result."""
    count = 20
    spike_outcomes = {4, 8, 12, 16}
    rows = []
    for index, day in enumerate(days(count)):
        rows.append(
            day_row(
                day,
                hrv=90.0 if index in spike_outcomes else 50.0,
                steps=9000 if index + 1 in spike_outcomes else 3000,
                active_min=20.0,
                sed_min=30.0,
            )
        )
    cells = lag_tests(rows, early_below=14)
    lag_1 = next(
        item
        for item in cells
        if item.predictor == "steps" and item.outcome == "hrv" and item.lag == 1
    )
    lag_2 = next(
        item
        for item in cells
        if item.predictor == "steps" and item.outcome == "hrv" and item.lag == 2
    )
    assert lag_1.rho > 0
    assert lag_1.q < 0.2
    assert lag_1.strong
    assert lag_2.q >= 0.2
    assert not lag_2.strong
    assert lag_tests(flat_rows(12), early_below=14) == ()


def test_cooldown_blocks_an_angle_and_the_same_run_stays_new() -> None:
    """Novelty is 0 inside five days, 1 for the same run, and 0.7 after that."""
    draft = Draft(
        fingerprint="effect:Habit A:lat_min",
        score=4.0,
        n=20,
        early=False,
        evidence={"n": 20, "early": False},
        summary="Difference of 1.00 in sleep latency with the habit Habit A (n=20).",
    )
    today = date(2024, 6, 23)
    run_key = "2024-06-22|weekend"
    cooled = {draft.fingerprint: Shown(day=date(2024, 6, 22), n_ev=19, run="other")}
    ranked = rank_candidates((draft,), cooled, today=today, run_key=run_key)
    assert ranked[0].novelty == 0.0
    same = {draft.fingerprint: Shown(day=date(2024, 6, 22), n_ev=19, run=run_key)}
    assert novelty_of(draft.fingerprint, 20, same, today=today, run_key=run_key) == 1.0
    later = {draft.fingerprint: Shown(day=date(2024, 6, 1), n_ev=10, run="other")}
    assert novelty_of(draft.fingerprint, 20, later, today=today, run_key=run_key) == 0.7
    assert novelty_of("missing", 20, cooled, today=today, run_key=run_key) == 1.0


def test_cycle_contrast_and_weight_slope_have_known_signs(tmp_path: Path) -> None:
    """A phase split in HRV is a cycle contrast. A straight line has slope 0.7."""
    rows = []
    for day in days(21):
        hrv = 80.0 if day.weekday() <= 1 else 40.0
        rows.append(
            day_row(
                day,
                hrv=hrv,
                bedtime_end=datetime(day.year, day.month, day.day, 12, 0, tzinfo=UTC),
            )
        )
    indices = compute_indices(rows, targets().mad_floors)
    cycle = ScheduledCycle(
        weekday=0,
        hour=8,
        steps=(CycleStep(start=date(2024, 6, 1), amount=1.0),),
        tag_code=None,
        comment_pattern=None,
    )
    readout = read_cycle(rows, indices, cycle, (), ZONE)
    contrast = next(item for item in readout.contrasts if item.outcome == "hrv")
    assert contrast.offered
    assert contrast.diff > 0.4
    points = tuple(
        WeightPoint(
            day=START + timedelta(days=7 * index),
            kg=60.0 + 0.7 * index,
            from_profile=False,
        )
        for index in range(4)
    )
    fitted = merge_weight((), points)
    assert fitted is not None
    assert fitted.weekly_slope == pytest.approx(0.7, abs=1e-6)
    assert fitted.low is not None and fitted.high is not None
    assert fitted.profile_note is False
    replaced = merge_weight(
        (WeightPoint(day=points[0].day, kg=1.0, from_profile=True),),
        points,
    )
    assert replaced is not None
    assert replaced.points[0].kg == pytest.approx(60.0)
    assert replaced.profile_note is False
    log_path = tmp_path / "weight.json"
    log_path.write_text(
        json.dumps([{"day": "2024-06-01", "kg": 60}, {"day": "2024-06-08", "kg": 60.7}]),
        encoding="utf-8",
    )
    loaded = load_weight_log(log_path)
    assert loaded[1].kg == pytest.approx(60.7)
    with pytest.raises(ConfigError, match="weight log is missing"):
        load_weight_log(tmp_path / "missing.json")


def test_brief_finds_the_planted_effect_and_passes_the_contract(tmp_path: Path) -> None:
    """A warehouse habit turns a hold day off quiet and still passes validation."""
    count = 20
    database = tmp_path / "data" / "oura.duckdb"
    database.parent.mkdir()
    _plant(database, days(count))
    moment = datetime(2024, 6, 23, 10, 0, tzinfo=UTC)
    config = load_analytics(
        {
            ANALYTICS_FILE_ENV: str(
                analytics_path(
                    tmp_path / "analytics.json",
                    {
                        "tag_names": {"tag_habit_a": "Habit A"},
                        "sensitive_tag_codes": ["tag_custom_private_1"],
                        "named_periods": [{"id": "period_a", "end": "2024-06-10"}],
                        "usable_variance": False,
                    },
                )
            )
        }
    )
    document = generate_brief(database, ZONE, config, now=moment)
    result = validate_document(document)
    assert result.ok, [issue.message for issue in result.issues]
    meta = document["meta"]
    assert isinstance(meta, dict)
    assert meta["quiet"] is False
    assert document["angles"] == []
    chat = document["chat"]
    assert isinstance(chat, list)
    assert len(chat) == 2
    candidates = document["candidates"]
    assert isinstance(candidates, list)
    assert candidates
    top = candidates[0]
    assert isinstance(top, dict)
    assert chat[1] == top["summary"]
    summary = str(top["summary"])
    assert "Difference" in summary
    assert "n=" in summary
    assert "caused" not in summary
    assert "Early signal" not in summary
    evidence = top["evidence"]
    assert isinstance(evidence, dict)
    assert evidence["n"] >= 14
    assert evidence["early"] is False
    encoded = json.dumps(document)
    assert "tag_custom_private_1" not in encoded
    assert "not-an-address" not in encoded
    assert "Private habit" in encoded
    opened = open_warehouse(database)
    try:
        stored = load_tags(opened, ZONE)
    finally:
        opened.close()
    assert any(item.code == "tag_custom_private_1" for item in stored)
    assert "\u2014" not in encoded
    registry = document["registry"]
    assert isinstance(registry, list)
    fatigue = next(item for item in registry if isinstance(item, dict) and item["id"] == "fatigue")
    forest = next(item for item in registry if isinstance(item, dict) and item["id"] == "forest")
    assert fatigue["early"] is False
    assert forest["early"] is True
    assert int(str(forest["n"])) >= 14
    blocks = document["c"]
    assert isinstance(blocks, list)
    assert any(isinstance(item, dict) and item["id"] == "calendar" for item in blocks)
    assert any(isinstance(item, dict) and item["id"] == "periods" for item in blocks)
    cooled = {
        "shown": {
            str(top["fingerprint"]): {
                "day": "2024-06-22",
                "n_ev": evidence["n"],
                "run": "other",
            }
        }
    }
    state = tmp_path / "state.json"
    state.write_text(json.dumps(cooled), encoding="utf-8")
    again = generate_brief(
        database,
        ZONE,
        replace(config, state_path=state),
        now=moment,
    )
    again_candidates = again["candidates"]
    assert isinstance(again_candidates, list)
    matched = next(
        item
        for item in again_candidates
        if isinstance(item, dict) and item["fingerprint"] == top["fingerprint"]
    )
    assert matched["novelty"] == 0.0
    angled = dict(again)
    angled["angles"] = [
        {
            "fingerprint": top["fingerprint"],
            "title": "Look",
            "takeaway": "Same numbers.",
            "caveat": "Short history.",
        }
    ]
    assert not validate_document(angled).ok


def test_state_file_edges(tmp_path: Path) -> None:
    """A missing state file is an empty history. A bad record is an error."""
    assert load_shown(None) == {}
    assert load_shown(tmp_path / "missing.json") == {}
    bad = tmp_path / "state.json"
    bad.write_text(
        json.dumps({"shown": {"effect:Habit A:hrv": {"day": "2024-06-01"}}}),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="brief state record needs"):
        load_shown(bad)
    empty = build_drafts(
        habits=(),
        lags=(),
        anomalies=(),
        last_index=0,
        regime=None,
        cumulative_h=0.0,
        last_day=START,
        valid_n=5,
        cycle=None,
        weight=None,
        early_below=14,
    )
    assert empty == ()


def test_remaining_forecast_cycle_and_log_edges(tmp_path: Path) -> None:
    """Short series, a lone weekend, and a bad log stay explicit."""
    missing_total = [day_row(day, total_h=None, night_h=None) for day in days(6)]
    assert build_forecasts(missing_total, targets(), early_below=14).total_h is None
    lone = []
    for index, day in enumerate(days(7)):
        total = 9.0 if index == 6 else 7.0
        lone.append(day_row(day, total_h=total, night_h=total))
    sleep = build_forecasts(lone, targets(), early_below=14).total_h
    assert sleep is not None
    assert sleep.points[0].yhat == pytest.approx(7.0)
    saturday_only = [
        day_row(day, total_h=9.0 if day.weekday() >= 5 else 7.0, night_h=8.0)
        for day in days(5, start=date(2024, 6, 4))
    ]
    mixed = build_forecasts(saturday_only, targets(), early_below=14).total_h
    assert mixed is not None
    assert mixed.mae is not None
    single = build_forecasts([day_row(days(1)[0])], targets(), early_below=14)
    assert single.total_h is not None
    assert single.total_h.mae is None
    fans = build_forecasts(flat_rows(5), targets(), early_below=14)
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    write_forecast_log(empty, fans, made_at=datetime(2024, 6, 20, tzinfo=UTC), timezone=ZONE)
    assert "total_h" in empty.read_text(encoding="utf-8")
    blank = tmp_path / "blank.csv"
    blank.write_text("made_at,target_day,metric,yhat,method\n,,,,\n", encoding="utf-8")
    with pytest.raises(BriefError, match="forecast log is not usable"):
        write_forecast_log(blank, fans, made_at=datetime(2024, 6, 20, tzinfo=UTC), timezone=ZONE)
    blocked = tmp_path / "blocked.csv"
    blocked.write_text("x", encoding="utf-8")
    blocked.chmod(0)
    try:
        with pytest.raises(BriefError, match="cannot read the forecast log"):
            write_forecast_log(
                blocked,
                fans,
                made_at=datetime(2024, 6, 20, tzinfo=UTC),
                timezone=ZONE,
            )
    finally:
        blocked.chmod(0o644)
    with pytest.raises(BriefError, match="cannot write the forecast log"):
        write_forecast_log(
            tmp_path / "missing" / "log.csv",
            fans,
            made_at=datetime(2024, 6, 20, tzinfo=UTC),
            timezone=ZONE,
        )


def test_tags_naps_steps_and_bedtime_lags(tmp_path: Path) -> None:
    """Derived exposures and a bedtime lag are computed from the frame."""
    import duckdb

    from oura_lab.brief.effects import _hedges, _percentile

    empty = duckdb.connect()
    try:
        assert load_tags(empty, ZONE) == ()
    finally:
        empty.close()
    database = tmp_path / "tags.duckdb"
    connection = connect(database)
    create_schema(connection)
    connection.execute(
        """
        INSERT INTO enhanced_tag (id, tag_type_code, start_time, comment)
        VALUES
            ('blank', '', '2024-06-03T12:00:00+00:00', '  '),
            ('bad', 'tag_habit_a', 'not-a-time', NULL),
            ('named', 'tag_generic_habit_a', '2024-06-04T16:00:00+00:00', 'note')
        """
    )
    try:
        with pytest.raises(BriefError, match="start_time"):
            load_tags(connection, ZONE)
        connection.execute("DELETE FROM enhanced_tag")
        connection.execute(
            """
            INSERT INTO enhanced_tag (id, tag_type_code, start_time)
            VALUES ('empty', NULL, '2024-06-03T12:00:00+00:00'),
                   ('nostart', 'tag_habit_a', NULL)
            """
        )
        assert load_tags(connection, ZONE) == ()
    finally:
        connection.close()
    rows = []
    for index, day in enumerate(days(12)):
        naps = (Nap(start_h=16.0, hours=1.0),) if index < 4 else ()
        rows.append(
            day_row(
                day,
                steps=1000 if index < 6 else 8000,
                active_min=10.0,
                sed_min=20.0,
                stress_high_min=15.0,
                naps=naps,
                hrv=None if index == 3 else 40.0 + index,
                bed_min=100.0 + index,
                complete=index != 11,
            )
        )
    tags = [
        TagRow(
            code="tag_generic_habit_a",
            start=datetime(day.year, day.month, day.day, 16, 0, tzinfo=UTC),
            comment=None,
        )
        for day in days(8)
    ]
    tags.append(
        TagRow(
            code="custom_skip",
            start=datetime(2024, 6, 3, 12, 0, tzinfo=UTC),
            comment=None,
        )
    )
    config = replace(targets(), late_window_codes=("tag_generic_habit_a",))
    found = habit_tests(rows, tags, config, early_below=14)
    names = {item.exposure for item in found}
    assert "Habit A" in names
    assert "Late Habit A" in names
    assert "Any nap" in names
    assert "Late or long nap" in names
    assert "Steps above your median" in names
    assert "custom_skip" not in names
    cells = lag_tests(rows, early_below=14)
    assert any(item.predictor == "bed_min" and item.lag == 0 for item in cells)
    assert _hedges([1.0], [1.0, 2.0], 1.0) is None
    assert _hedges([1.0, 1.0], [1.0, 1.0], 0.0) is None
    assert _percentile((), 0.5) == 0.0


def test_candidate_sources_and_state_errors(tmp_path: Path) -> None:
    """Every candidate source renders, and a bad state file is rejected."""
    from oura_lab.brief.cycle import CycleContrast, CycleReadout
    from oura_lab.brief.effects import HabitTest, LagCell
    from oura_lab.brief.indices import Anomaly, Regime
    from oura_lab.brief.weight import WeightReadout

    habit = HabitTest(
        exposure="Habit A",
        outcome="hrv",
        n_with=5,
        n_without=5,
        g=1.2,
        low=0.2,
        high=2.0,
        p=0.01,
        q=0.04,
        early=True,
    )
    weak = HabitTest(
        exposure="Habit B",
        outcome="hrv",
        n_with=2,
        n_without=2,
        g=1.0,
        low=0.0,
        high=1.0,
        p=0.5,
        q=0.5,
        early=True,
    )
    lag = LagCell(
        predictor="steps",
        outcome="hrv",
        lag=1,
        n=10,
        rho=0.5,
        p=0.02,
        q=0.08,
        early=True,
    )
    anomaly = Anomaly(metric="hrv", index=4, day=START, z=-2.4, adv=True)
    other = Anomaly(metric="temp", index=1, day=START, z=2.5, adv=True)
    regime = Regime(direction="up", index=3, day=START)
    contrast = CycleContrast(
        outcome="hrv",
        diff=0.6,
        n_early=4,
        n_rest=6,
        mean_early=0.4,
        mean_rest=-0.2,
    )
    quiet_contrast = CycleContrast(
        outcome="temp",
        diff=0.1,
        n_early=4,
        n_rest=6,
        mean_early=0.1,
        mean_rest=0.0,
    )
    cycle = CycleReadout(n=10, means=(), contrasts=(contrast, quiet_contrast))
    weight = WeightReadout(
        points=(WeightPoint(day=START, kg=60.0, from_profile=False),) * 4,
        weekly_slope=0.2,
        low=0.1,
        high=0.3,
        profile_note=False,
    )
    drafts = build_drafts(
        habits=(habit, weak),
        lags=(lag,),
        anomalies=(anomaly, other),
        last_index=4,
        regime=regime,
        cumulative_h=1.2,
        last_day=START,
        valid_n=10,
        cycle=cycle,
        weight=weight,
        early_below=14,
    )
    fingerprints = {item.fingerprint for item in drafts}
    assert "effect:Habit A:hrv" in fingerprints
    assert "effect:Habit B:hrv" not in fingerprints
    assert "lag:steps:hrv:1" in fingerprints
    assert "anomaly:hrv:2024-06-03" in fingerprints
    assert "anomaly:temp:2024-06-03" not in fingerprints
    assert any(item.startswith("regime:") for item in fingerprints)
    assert any(item.startswith("debt:") for item in fingerprints)
    assert "cycle:hrv" in fingerprints
    assert "cycle:temp" not in fingerprints
    assert "weight:4" in fingerprints
    assert all("caused" not in item.summary for item in drafts)
    assert any(item.summary.endswith("Early signal.") for item in drafts)
    ranked = rank_candidates(drafts, {}, today=START, run_key="2024-06-03|weekday_morning")
    assert ranked[0].as_dict()["fingerprint"] == ranked[0].fingerprint
    tiny = build_drafts(
        habits=(),
        lags=(),
        anomalies=(),
        last_index=0,
        regime=None,
        cumulative_h=0.01,
        last_day=START,
        valid_n=20,
        cycle=None,
        weight=WeightReadout(points=(), weekly_slope=None, low=None, high=None, profile_note=False),
        early_below=14,
    )
    assert tiny == ()
    state = tmp_path / "state.json"
    state.write_text("[]", encoding="utf-8")
    with pytest.raises(ConfigError, match="JSON object"):
        load_shown(state)
    state.write_text(json.dumps({"extra": 1}), encoding="utf-8")
    with pytest.raises(ConfigError, match="unknown key"):
        load_shown(state)
    state.write_text(json.dumps({"shown": []}), encoding="utf-8")
    with pytest.raises(ConfigError, match="shown must be"):
        load_shown(state)
    state.write_text(
        json.dumps({"shown": {"": {"day": "2024-06-01", "n_ev": 1, "run": "a"}}}),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="fingerprints must be strings"):
        load_shown(state)
    state.write_text(json.dumps({"shown": {"fp": []}}), encoding="utf-8")
    with pytest.raises(ConfigError, match="record must be"):
        load_shown(state)
    state.write_text(
        json.dumps({"shown": {"fp": {"day": "nope", "n_ev": 1, "run": "a"}}}),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="date string"):
        load_shown(state)
    state.write_text(
        json.dumps({"shown": {"fp": {"day": "2024-06-01", "n_ev": -1, "run": "a"}}}),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="n_ev"):
        load_shown(state)
    state.write_text(
        json.dumps({"shown": {"fp": {"day": "2024-06-01", "n_ev": 1, "run": "  "}}}),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="run must be"):
        load_shown(state)
    with pytest.raises(ConfigError, match="brief state file is missing"):
        load_shown(tmp_path)


def test_weight_log_and_profile_edges(tmp_path: Path) -> None:
    """Weight rejects a bad log and skips a short series."""
    import duckdb

    from oura_lab.brief.weight import load_profile_weight

    empty = duckdb.connect()
    try:
        assert load_profile_weight(empty, ZONE) == ()
    finally:
        empty.close()
    assert load_weight_log(None) == ()
    path = tmp_path / "weight.json"
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(ConfigError, match="must be a list"):
        load_weight_log(path)
    path.write_text(json.dumps([{"day": "2024-06-01"}]), encoding="utf-8")
    with pytest.raises(ConfigError, match="needs day and kg"):
        load_weight_log(path)
    path.write_text(json.dumps([{"day": "2024-06-01", "kg": 60, "note": "x"}]), encoding="utf-8")
    with pytest.raises(ConfigError, match="unknown key"):
        load_weight_log(path)
    path.write_text(json.dumps(["nope"]), encoding="utf-8")
    with pytest.raises(ConfigError, match="JSON object"):
        load_weight_log(path)
    path.write_text(json.dumps([{"day": "2024-06-01", "kg": True}]), encoding="utf-8")
    with pytest.raises(ConfigError, match="kg must be a number"):
        load_weight_log(path)
    path.write_text(json.dumps([{"day": "bad", "kg": 60}]), encoding="utf-8")
    with pytest.raises(ConfigError, match="date string"):
        load_weight_log(path)
    path.write_text(json.dumps([{"day": 1, "kg": 60}]), encoding="utf-8")
    with pytest.raises(ConfigError, match="date string"):
        load_weight_log(path)
    database = tmp_path / "profile.duckdb"
    connection = connect(database)
    create_schema(connection)
    connection.execute(
        """
        INSERT INTO personal_info (id, weight, synced_at)
        VALUES ('empty', NULL, NULL), ('no-day', 60, NULL)
        """
    )
    try:
        assert load_profile_weight(connection, ZONE) == ()
    finally:
        connection.close()
    short = merge_weight(
        (WeightPoint(day=START, kg=60.0, from_profile=True),),
        (),
    )
    assert short is not None
    assert short.weekly_slope is None
    assert short.profile_note is True


def test_brief_writes_the_forecast_log_and_the_cycle_block(tmp_path: Path) -> None:
    """The log is opt-in, and a configured cycle adds the dose block."""
    data = tmp_path / "data"
    data.mkdir()
    series = days(8)
    write_warehouse(data / "oura.duckdb", series)
    log_path = tmp_path / "forecast.csv"
    analytics = load_analytics(
        {
            ANALYTICS_FILE_ENV: str(
                analytics_path(
                    tmp_path / "analytics.json",
                    {
                        "forecast_log_path": str(log_path),
                        "scheduled_cycle": {
                            "weekday": 0,
                            "hour": 8,
                            "steps": [{"from": "2024-06-01", "amount": 1}],
                        },
                    },
                )
            )
        }
    )
    document = generate_brief(
        data / "oura.duckdb",
        ZONE,
        analytics,
        now=datetime(2024, 6, 20, 12, 0, tzinfo=UTC),
    )
    assert validate_document(document).ok
    assert log_path.is_file()
    text = log_path.read_text(encoding="utf-8")
    assert "ewma_selected_alpha" in text
    assert "day_type_mean" in text
    blocks = document["c"]
    assert isinstance(blocks, list)
    dose = next(item for item in blocks if isinstance(item, dict) and item["id"] == "dose")
    assert dose["early"] is True
    assert "medication" not in str(dose["note"])
    pushed = tmp_path / "push"
    pushed.mkdir()
    write_warehouse(
        pushed / "oura.duckdb",
        series,
        last={"hrv": 54, "rhr": 48, "score": 80, "temp": 0.0, "seconds": 8 * 3600},
    )
    plain = load_analytics({ANALYTICS_FILE_ENV: str(analytics_path(tmp_path / "plain.json"))})
    quiet_off = generate_brief(
        pushed / "oura.duckdb",
        ZONE,
        plain,
        now=datetime(2024, 6, 12, 15, 0, tzinfo=UTC),
    )
    chat = quiet_off["chat"]
    assert isinstance(chat, list)
    assert chat[1] == "No change stands outside your baseline."


def test_parser_and_assembler_edges(tmp_path: Path) -> None:
    """Error branches in the private parsers still name the problem."""
    from oura_lab.brief.assemble import (
        _cycle_block,
        _lag_block,
        _sleep_payload,
        _weight_block,
    )
    from oura_lab.brief.config import _parse_analytics
    from oura_lab.brief.cycle import read_cycle as cycle_read
    from oura_lab.brief.effects import LagCell, _bootstrap, _lag_pair, _median, _timestamp
    from oura_lab.brief.forecasts import FanPoint, SleepFan
    from oura_lab.brief.weight import _fit, _kg, _sync_day

    base = {"weekday_sleep_target_hours": 8, "weekend_sleep_target_hours": 8}
    rejected = [
        ({**base, "scheduled_cycle": {"weekday": 0, "hour": 9, "steps": [], "nope": 1}}, "unknown"),
        ({**base, "scheduled_cycle": {"weekday": 0, "hour": 9, "steps": {}}}, "must be a list"),
        (
            {
                **base,
                "scheduled_cycle": {"weekday": 0, "hour": 9, "steps": [{"from": "2024-01-01"}]},
            },
            "needs from and amount",
        ),
        (
            {
                **base,
                "scheduled_cycle": {
                    "weekday": 0,
                    "hour": 9,
                    "steps": [{"from": "2024-01-01", "amount": 1, "x": 1}],
                },
            },
            "unknown key",
        ),
        ({**base, "named_periods": {}}, "must be a list"),
        (
            {**base, "named_periods": [{"id": "period_a", "end": "2024-01-01", "x": 1}]},
            "unknown key",
        ),
        ({**base, "named_periods": [{"id": "", "end": "2024-01-01"}]}, "id must be a string"),
        ({**base, "late_window_codes": "nope"}, "must be a list"),
        (
            {**base, "scheduled_cycle": {"weekday": 0, "hour": 9, "steps": [], "tag_code": 1}},
            "must be a string",
        ),
        (
            {**base, "scheduled_cycle": {"weekday": "x", "hour": 9, "steps": []}},
            "must be an integer",
        ),
        (
            {**base, "scheduled_cycle": {"weekday": 1.5, "hour": 9, "steps": []}},
            "must be an integer",
        ),
        (
            {
                **base,
                "scheduled_cycle": {
                    "weekday": 0,
                    "hour": 9,
                    "steps": [{"from": "2024-01-01", "amount": "x"}],
                },
            },
            "must be a number",
        ),
        (
            {
                **base,
                "scheduled_cycle": {
                    "weekday": 0,
                    "hour": 9,
                    "steps": [{"from": 1, "amount": 1}],
                },
            },
            "date string",
        ),
        (
            {
                **base,
                "scheduled_cycle": {
                    "weekday": 0,
                    "hour": 9,
                    "steps": [{"from": "bad", "amount": 1}],
                },
            },
            "date string",
        ),
    ]
    for payload, match in rejected:
        with pytest.raises(ConfigError, match=match):
            _parse_analytics(payload)
    blank = _parse_analytics(
        {
            **base,
            "scheduled_cycle": {"weekday": 0, "hour": 9, "steps": [], "comment_pattern": "  "},
        }
    )
    assert blank.scheduled_cycle is not None
    assert blank.scheduled_cycle.comment_pattern is None
    with pytest.raises(ConfigError, match="finite"):
        _parse_analytics(
            {
                **base,
                "scheduled_cycle": {
                    "weekday": 0,
                    "hour": 9,
                    "steps": [{"from": "2024-01-01", "amount": float("inf")}],
                },
            }
        )
    state = tmp_path / "state.json"
    state.write_text(
        json.dumps({"shown": {"fp": {"day": "2024-06-01", "n_ev": 1, "run": "a", "x": 1}}}),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="unknown key"):
        load_shown(state)
    state.write_text(
        json.dumps({"shown": {"fp": {"day": 1, "n_ev": 1, "run": "a"}}}),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="date string"):
        load_shown(state)
    assert _timestamp(None, ZONE) is None
    assert _timestamp("", ZONE) is None
    assert _timestamp(datetime(2024, 6, 1, 12, tzinfo=UTC), ZONE).hour == 12
    naive = _timestamp(datetime(2024, 6, 1, 12), ZONE)
    assert naive is not None and naive.tzinfo is not None
    assert _timestamp("2024-06-01T12:00:00Z", ZONE).hour == 12
    with pytest.raises(BriefError, match="start_time"):
        _timestamp(5, ZONE)
    assert _median([1.0, 2.0, 3.0, 4.0]) == pytest.approx(2.5)
    from oura_lab.brief.effects import _display_name, _exposures, _percentile

    assert _display_name("tag_habit_b", {}) == "Habit B"
    assert _display_name("tag_", {}) is None
    assert _display_name("tag_generic_", {}) is None
    assert _display_name("plain", {}) is None
    assert _percentile([1.0, 3.0], 0.0) == 1.0
    hidden = day_row(START, complete=False)
    assert (
        _exposures(
            [hidden],
            [TagRow(code="tag_habit_a", start=datetime(2024, 6, 3, 12, tzinfo=UTC), comment=None)],
            replace(targets(), tag_names={"tag_habit_a": "Habit A"}),
        )
        == {}
    )
    from oura_lab.brief.weight import _percentile as weight_percentile
    from oura_lab.brief.weight import _required_kg

    assert weight_percentile([1.0, 3.0], 0.0) == 1.0
    with pytest.raises(ConfigError, match="kg must be a number"):
        _required_kg(float("nan"))
    assert _bootstrap([1.0, 1.0], [1.0, 1.0], 0.0) == (0.0, 0.0)
    incomplete = day_row(START, complete=False, valid=False, hrv=None, bed_min=None)
    assert _lag_pair(incomplete, {START: incomplete}, "bed_min", "hrv", 1) is None
    assert _lag_pair(incomplete, {START: incomplete}, "bed_min", "hrv", 0) is None
    present = day_row(START, bed_min=None, hrv=None)
    assert _lag_pair(present, {START: present}, "bed_min", "hrv", 0) is None
    rows = [
        day_row(
            day,
            hrv=None if index == 0 else 50.0,
            bedtime_end=None
            if index == 1
            else datetime(day.year, day.month, day.day, 12, tzinfo=UTC),
        )
        for index, day in enumerate(days(14))
    ]
    indices = compute_indices(rows, targets().mad_floors)
    cycle = ScheduledCycle(
        weekday=0,
        hour=8,
        steps=(
            CycleStep(start=date(2024, 6, 20), amount=1.0),
            CycleStep(start=date(2024, 6, 1), amount=2.0),
        ),
        tag_code="tag_generic_marker",
        comment_pattern="marker",
    )
    tags = (
        TagRow(code="tag_generic_marker", start=datetime(2024, 6, 1, 9, tzinfo=UTC), comment=None),
        TagRow(code="other", start=datetime(2024, 6, 2, 9, tzinfo=UTC), comment="Marker note"),
        TagRow(code="other", start=datetime(2024, 6, 3, 9, tzinfo=UTC), comment="nope"),
    )
    readout = cycle_read(rows, indices, cycle, tags, ZONE)
    no_steps = ScheduledCycle(
        weekday=0,
        hour=8,
        steps=(),
        tag_code=None,
        comment_pattern=None,
    )
    assert cycle_read([], indices, no_steps, (), ZONE).means == ()
    assert cycle_read(rows[:7], indices, no_steps, (), ZONE).n == 7
    from oura_lab.brief.cycle import _matches

    assert (
        _matches(
            TagRow(code="other", start=datetime(2024, 6, 3, 9, tzinfo=UTC), comment=None),
            cycle,
        )
        is False
    )
    from oura_lab.brief.config import MadFloors
    from oura_lab.brief.effects import _draft_habit

    assert (
        _draft_habit("Habit A", "hrv", [1.0, 1.0, 1.0], [1.0, 1.0, 1.0], MadFloors(hrv=0.0), 14)
        is None
    )
    many = [
        TagRow(
            code="tag_habit_a",
            start=datetime(day.year, day.month, day.day, 12, tzinfo=UTC),
            comment=None,
        )
        for day in days(4)
    ]
    habit_tests(
        flat_rows(8),
        many,
        replace(targets(), tag_names={"tag_habit_a": "Habit A"}, mad_floors=MadFloors(hrv=0.0)),
        early_below=14,
    )
    invalid = day_row(START + timedelta(days=1), complete=True, valid=False)
    assert _lag_pair(day_row(START, hrv=40.0), {invalid.day: invalid}, "hrv", "hrv", 1) is None
    from oura_lab.brief.weight import _bootstrap as weight_bootstrap

    assert weight_bootstrap([0.0, 0.0, 0.0], [1.0, 2.0, 3.0]) == (None, None)
    later = day_row(START + timedelta(days=1), complete=False)
    source = day_row(START, stress_high_min=10.0)
    assert _lag_pair(source, {later.day: later}, "stress_high_min", "stress_high_min", 1) is None
    assert readout.n == 14
    block = _cycle_block(readout)
    assert block["id"] == "dose"
    lag_block = _lag_block(
        (
            LagCell(
                predictor="bed_min",
                outcome="hrv",
                lag=0,
                n=8,
                rho=0.2,
                p=0.2,
                q=0.4,
                early=True,
            ),
        ),
        8,
    )
    assert lag_block["id"] == "lagmap"
    fan = SleepFan(
        n=1,
        early=True,
        mae=None,
        mae_naive=None,
        scale=0.5,
        points=(FanPoint(day=START, yhat=8.0, low=7.0, high=9.0),),
    )
    with pytest.raises(BriefError, match="missing a target"):
        _sleep_payload(fan)
    assert _sleep_payload(None) is None
    from oura_lab.brief.cycle import CycleContrast, CycleReadout, PhaseMean

    filled = CycleReadout(
        n=4,
        means=(PhaseMean(outcome="hrv", amount=None, phase=0, mean_z=0.1, n=2),),
        contrasts=(
            CycleContrast(
                outcome="hrv",
                diff=0.5,
                n_early=3,
                n_rest=3,
                mean_early=0.4,
                mean_rest=-0.1,
            ),
        ),
    )
    assert _cycle_block(filled)["contrasts"]
    noted = merge_weight((), (WeightPoint(day=START, kg=60.0, from_profile=False),))
    assert noted is not None
    assert "note" not in _weight_block(noted)
    assert _kg(None) is None
    with pytest.raises(BriefError, match="weight"):
        _kg("nope")
    with pytest.raises(BriefError, match="weight"):
        _kg(float("nan"))
    assert _sync_day(None, ZONE) is None
    assert _sync_day(date(2024, 6, 1), ZONE) == date(2024, 6, 1)
    assert _sync_day("2024-06-01T00:00:00Z", ZONE) == date(2024, 6, 1)
    assert _sync_day(datetime(2024, 6, 1, 1), ZONE) == date(2024, 6, 1)
    with pytest.raises(BriefError, match="synced_at"):
        _sync_day("bad", ZONE)
    with pytest.raises(BriefError, match="synced_at"):
        _sync_day(1, ZONE)
    same_day = tuple(
        WeightPoint(day=START, kg=60.0 + index, from_profile=False) for index in range(3)
    )
    assert _fit(same_day) == (None, None, None)
    data = tmp_path / "early"
    data.mkdir()
    write_warehouse(data / "oura.duckdb", days(5))
    document = generate_brief(
        data / "oura.duckdb",
        ZONE,
        load_analytics({ANALYTICS_FILE_ENV: str(analytics_path(tmp_path / "plain.json"))}),
        now=datetime(2024, 6, 1, 12, tzinfo=UTC),
    )
    registry = document["registry"]
    assert isinstance(registry, list)
    assert all(not (isinstance(item, dict) and item["id"] == "forest") for item in registry)


def _plant(path: Path, series: list[date]) -> None:
    connection = connect(path)
    create_schema(connection)
    high = {series[index + 1] for index in range(0, len(series) - 1, 2)}
    for index, day in enumerate(series):
        start = datetime(day.year, day.month, day.day, 23, 0, tzinfo=UTC) - timedelta(days=1)
        end = datetime(day.year, day.month, day.day, 7, 0, tzinfo=UTC)
        latency = 40 * 60 if day in high else 5 * 60
        connection.execute(
            """
            INSERT INTO sleep (
                id, day, type, bedtime_start, bedtime_end, total_sleep_duration,
                latency, average_hrv, lowest_heart_rate, awake_time
            ) VALUES (?, ?, 'long_sleep', ?, ?, ?, ?, 50, 48, 600)
            """,
            [f"s{index}", day, start.isoformat(), end.isoformat(), 8 * 3600, latency],
        )
        connection.execute(
            """
            INSERT INTO daily_readiness (id, day, score, temperature_deviation)
            VALUES (?, ?, 80, 0)
            """,
            [f"r{index}", day],
        )
        connection.execute(
            "INSERT INTO daily_activity (id, day, steps) VALUES (?, ?, 4000)",
            [f"a{index}", day],
        )
        if index % 2 == 0 and index < len(series) - 1:
            stamp = datetime(day.year, day.month, day.day, 12, 0, tzinfo=UTC)
            connection.execute(
                """
                INSERT INTO enhanced_tag (id, tag_type_code, start_time, start_day)
                VALUES (?, 'tag_habit_a', ?, ?)
                """,
                [f"tag{index}", stamp.isoformat(), day],
            )
        if index < 6:
            stamp = datetime(day.year, day.month, day.day, 11, 0, tzinfo=UTC)
            connection.execute(
                """
                INSERT INTO enhanced_tag (id, tag_type_code, start_time, start_day)
                VALUES (?, 'tag_custom_private_1', ?, ?)
                """,
                [f"private{index}", stamp.isoformat(), day],
            )
    connection.execute(
        """
        INSERT INTO personal_info (id, weight, email, synced_at)
        VALUES ('profile', 60.0, 'not-an-address', ?)
        """,
        [datetime(2024, 6, 20, 1, 0, tzinfo=UTC)],
    )
    connection.close()
