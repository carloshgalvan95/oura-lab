"""The warehouse snapshot builder: states, contract, parity with the brief, and privacy."""

from __future__ import annotations

import json
import statistics
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from tests.backend.backend_support import USER_A, World, check, event, validator
from tests.backend.warehouse_support import FIRST_NIGHT, add_tags, clock_after, write_warehouse
from tests.support import FakeAPI

from oura_lab.backend import api_read, keys
from oura_lab.backend.memory import FakeClock
from oura_lab.backend.snapshot_builder import SnapshotBuildError, WarehouseSnapshotBuilder
from oura_lab.backend.sync_job import handler
from oura_lab.brief import BriefError, generate_brief
from oura_lab.brief.snapshot import (
    FEW_NIGHTS_LINE,
    MAX_ASSOCIATION_DAYS,
    MAX_WINDOW_NIGHTS,
    NO_NIGHTS_LINE,
    build_snapshot,
    generic_analytics,
)
from oura_lab.storage import SchemaError, connect
from oura_lab.validate import EARLY_BELOW, validate_snapshot

Snapshot = dict[str, Any]
Maker = Callable[..., tuple[Path, float]]


@pytest.fixture
def make_warehouse(tmp_path: Path) -> Maker:
    """Create a warehouse and return its path and a clock reading after the last night."""
    count = 0

    def make(nights: int, **options: Any) -> tuple[Path, float]:
        nonlocal count
        count += 1
        path = tmp_path / f"warehouse-{count}.duckdb"
        last = write_warehouse(path, nights, **options)
        return path, clock_after(last)

    return make


def _build(path: Path, now: float) -> Snapshot:
    return WarehouseSnapshotBuilder(FakeClock(now)).build(USER_A, path)


def _assert_contract(document: Snapshot) -> None:
    validator("snapshot.schema.json").validate(document)
    result = validate_snapshot(document)
    assert result.ok, [issue.message for issue in result.issues]
    encoded = json.dumps(document)
    assert "\u2014" not in encoded
    assert "\u2013" not in encoded
    assert USER_A not in encoded


def _blocks(document: Snapshot) -> dict[str, Snapshot]:
    return {block["id"]: block for block in document["blocks"]}


@pytest.fixture(scope="module")
def rich(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, float, Snapshot]:
    """Sixty nights, enough for every block, and the snapshot built from them once."""
    path = tmp_path_factory.mktemp("rich") / "warehouse.duckdb"
    now = clock_after(write_warehouse(path, 60))
    return path, now, _build(path, now)


@pytest.fixture(scope="module")
def long_history(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, float]:
    """More nights than the window, to check the caps."""
    path = tmp_path_factory.mktemp("long") / "warehouse.duckdb"
    return path, clock_after(write_warehouse(path, MAX_WINDOW_NIGHTS + 10))


def test_zero_nights_give_an_empty_quiet_snapshot(make_warehouse: Maker) -> None:
    """No valid night: one empty fatigue block with n 0, no verdict, no other block."""
    path, now = make_warehouse(0)
    document = _build(path, now)
    _assert_contract(document)
    assert document["verdict"] == {"mode": "hold", "line": NO_NIGHTS_LINE}
    assert document["meta"]["quiet"] is True
    assert document["stale"] is False
    assert document["blocks"] == [
        {"type": "line", "id": "fatigue", "n": 0, "early": True, "days": [], "index": []}
    ]


def test_nights_that_are_too_short_to_count_are_not_nights(make_warehouse: Maker) -> None:
    """A warehouse with rows but no valid night is still the empty snapshot."""
    path, now = make_warehouse(4)
    connection = connect(path)
    connection.execute("UPDATE sleep SET total_sleep_duration = 3600")
    connection.close()
    document = _build(path, now)
    _assert_contract(document)
    assert _blocks(document)["fatigue"]["n"] == 0
    assert document["verdict"]["line"] == NO_NIGHTS_LINE


@pytest.mark.parametrize("nights", [1, 4, 5, 9, 13])
def test_sparse_warehouses_report_the_exact_n_and_flag_early(
    make_warehouse: Maker, nights: int
) -> None:
    """Below 14 nights every block says so, and below 5 nights there is no verdict."""
    path, now = make_warehouse(nights)
    document = _build(path, now)
    _assert_contract(document)
    blocks = _blocks(document)
    assert blocks["fatigue"]["n"] == nights
    assert len(blocks["fatigue"]["days"]) == nights
    assert blocks["bands"]["n"] == nights
    assert blocks["stress_balance"]["n"] == nights
    for block in document["blocks"]:
        assert block["n"] < EARLY_BELOW
        assert block["early"] is True, block["id"]
    assert "Early signal" in blocks["fatigue"]["caption"]
    if nights < 5:
        assert document["verdict"] == {"mode": "hold", "line": FEW_NIGHTS_LINE}
        assert document["meta"]["quiet"] is True
    else:
        assert document["verdict"]["line"] != FEW_NIGHTS_LINE


def test_fourteen_nights_clear_the_early_flag_on_the_series_only(make_warehouse: Maker) -> None:
    """The series blocks follow their own n. The tests stay early on a small sample."""
    path, now = make_warehouse(EARLY_BELOW)
    blocks = _blocks(_build(path, now))
    assert blocks["fatigue"]["early"] is False
    assert blocks["bands"]["early"] is False
    assert blocks["forest"]["early"] is True
    assert blocks["lagmap"]["early"] is True


def test_a_rich_warehouse_produces_every_supported_block(
    rich: tuple[Path, float, Snapshot],
) -> None:
    """Sixty nights: line, columns, stacked, bars, and heatmap, each aligned and typed."""
    document = rich[2]
    _assert_contract(document)
    blocks = _blocks(document)
    assert [block["id"] for block in document["blocks"]] == [
        "fatigue",
        "stress_balance",
        "forest",
        "lagmap",
        "bands",
    ]
    assert {key: block["type"] for key, block in blocks.items()} == {
        "fatigue": "line",
        "stress_balance": "columns",
        "forest": "bars",
        "lagmap": "heatmap",
        "bands": "stacked",
    }
    fatigue = blocks["fatigue"]
    assert fatigue["n"] == 60
    assert fatigue["early"] is False
    assert fatigue["days"][0] == FIRST_NIGHT.isoformat()
    assert fatigue["days"][-1] == (FIRST_NIGHT + timedelta(days=59)).isoformat()
    for key in ("index", "ewma", "modes"):
        assert len(fatigue[key]) == 60
    assert blocks["forest"]["tests"]
    assert blocks["lagmap"]["cells"]
    assert set(blocks["lagmap"]["labels"]) == {
        name for cell in blocks["lagmap"]["cells"] for name in (cell["predictor"], cell["outcome"])
    }
    series = blocks["bands"]["series"]
    assert [item["name"] for item in series] == blocks["bands"]["ramp_order"]
    assert all(len(item["values"]) == 60 for item in series)
    stress = blocks["stress_balance"]
    assert len(stress["weekday_mean"]) == 7
    assert sum(stress["weekday_n"]) == sum(1 for item in stress["balance"] if item is not None)


def test_the_snapshot_matches_the_brief_engine(rich: tuple[Path, float, Snapshot]) -> None:
    """Verdict, series, and tests are the engine output, not a second computation."""
    path, now, document = rich
    moment = datetime.fromtimestamp(now, tz=UTC)
    brief = generate_brief(path, ZoneInfo("UTC"), generic_analytics(), now=moment)
    brief_blocks = {block["id"]: block for block in brief["c"]}
    blocks = _blocks(document)
    assert document["verdict"] == brief["verdict"]
    assert document["meta"] == brief["meta"]
    fatigue = brief_blocks["fatigue"]
    assert blocks["fatigue"]["days"] == fatigue["days"]
    assert blocks["fatigue"]["index"] == fatigue["index"]
    assert blocks["fatigue"]["ewma"] == fatigue["ewma"]
    assert blocks["fatigue"].get("regime") == fatigue["regime"]
    stress = brief_blocks["stress_balance"]
    assert blocks["stress_balance"]["balance"] == stress["balance"]
    assert blocks["stress_balance"]["stress_min"] == stress["stress_min"]
    forest = brief_blocks["forest"]
    assert blocks["forest"]["n"] == forest["n"]
    keep = ("exposure", "outcome", "n_with", "n_without", "g", "ci_low", "ci_high", "p", "q")
    assert [{key: test[key] for key in keep} for test in blocks["forest"]["tests"]] == [
        {key: test[key] for key in keep} for test in forest["tests"]
    ]
    assert blocks["lagmap"]["cells"] == brief_blocks["lagmap"]["cells"]


def test_the_series_window_is_capped_and_regime_is_rebased(
    long_history: tuple[Path, float],
) -> None:
    """Only the latest 90 valid nights are carried, and n is the carried count."""
    path, now = long_history
    document = _build(path, now)
    _assert_contract(document)
    fatigue = _blocks(document)["fatigue"]
    assert fatigue["n"] == MAX_WINDOW_NIGHTS
    assert fatigue["days"][-1] == (FIRST_NIGHT + timedelta(days=MAX_WINDOW_NIGHTS + 9)).isoformat()
    assert fatigue["days"][0] == (FIRST_NIGHT + timedelta(days=10)).isoformat()
    regime = fatigue.get("regime")
    if regime is not None:
        assert 0 <= regime["i"] < MAX_WINDOW_NIGHTS
    assert _blocks(document)["forest"]["n"] == MAX_WINDOW_NIGHTS + 10 <= MAX_ASSOCIATION_DAYS


def test_modes_use_the_verdict_edges(rich: tuple[Path, float, Snapshot]) -> None:
    """A night is recover at or above the upper edge, push at or below the lower edge."""
    fatigue = _blocks(rich[2])["fatigue"]
    for value, mode in zip(fatigue["index"], fatigue["modes"], strict=True):
        if value >= fatigue["hold_high"]:
            assert mode == "recover"
        elif value <= fatigue["hold_low"]:
            assert mode == "push"
        else:
            assert mode in {"hold", "recover"}


def test_missing_stress_and_naps_leave_those_blocks_and_rows_out(make_warehouse: Maker) -> None:
    """A missing value stays missing: no stress block, and no nap exposure from no naps."""
    path, now = make_warehouse(30, with_stress=False, with_naps=False)
    document = _build(path, now)
    _assert_contract(document)
    blocks = _blocks(document)
    assert "stress_balance" not in blocks
    exposures = {test["exposure"] for test in blocks["forest"]["tests"]}
    assert not any("nap" in name.lower() for name in exposures)


def test_a_missing_reading_stays_null_in_the_series(make_warehouse: Maker) -> None:
    """A night with no stress row is absent from the stress block, not a zero."""
    path, now = make_warehouse(20)
    connection = connect(path)
    connection.execute("UPDATE daily_stress SET recovery_high = NULL WHERE id = 't5'")
    connection.close()
    stress = _blocks(_build(path, now))["stress_balance"]
    position = stress["days"].index((FIRST_NIGHT + timedelta(days=5)).isoformat())
    assert stress["recovery_min"][position] is None
    assert stress["balance"][position] is None
    assert stress["stress_min"][position] is not None


def test_weight_is_drawn_only_when_the_warehouse_has_it(make_warehouse: Maker) -> None:
    """A stored profile weight becomes a scatter block with the 80 percent level."""
    path, now = make_warehouse(16, weights=16)
    document = _build(path, now)
    _assert_contract(document)
    weight = _blocks(document)["weight"]
    assert weight["type"] == "scatter"
    assert weight["n"] == 16
    assert weight["early"] is False
    assert weight["ci_level"] == 0.8
    assert len(weight["days"]) == len(weight["kg"]) == 16
    assert weight["anchor_day"] == weight["days"][-1]
    plain, plain_now = make_warehouse(20)
    assert "weight" not in _blocks(_build(plain, plain_now))


def _stored_night(path: Path, index: int) -> dict[str, Any]:
    connection = connect(path)
    try:
        cursor = connection.execute(
            "SELECT total_sleep_duration, latency, deep_sleep_duration, rem_sleep_duration,"
            " light_sleep_duration, awake_time, efficiency, sleep_phase_5_min, bedtime_start,"
            " bedtime_end FROM sleep WHERE id = ?",
            [f"s{index}"],
        )
        names = [column[0] for column in cursor.description]
        return dict(zip(names, cursor.fetchone() or (), strict=True))
    finally:
        connection.close()


def test_the_sleep_domain_carries_the_stored_facts(rich: tuple[Path, float, Snapshot]) -> None:
    """Each hub value is the warehouse value in the hub unit, not a derived score."""
    path, _now, document = rich
    sleep = document["domains"]["sleep"]
    assert sleep["id"] == "sleep"
    assert sleep["n"] == 60 and sleep["early"] is False
    assert sleep["caption"] == "n 60 nights in this window."
    assert len(sleep["days"]) == 60
    first = _stored_night(path, 0)
    assert sleep["days"][0] == FIRST_NIGHT.isoformat()
    assert sleep["total_sleep_min"][0] == round(first["total_sleep_duration"] / 60, 1)
    assert sleep["latency_min"][0] == round(first["latency"] / 60, 1)
    assert sleep["deep_min"][0] == round(first["deep_sleep_duration"] / 60, 1)
    assert sleep["rem_min"][0] == round(first["rem_sleep_duration"] / 60, 1)
    assert sleep["light_min"][0] == round(first["light_sleep_duration"] / 60, 1)
    assert sleep["awake_min"][0] == round(first["awake_time"] / 60, 1)
    assert sleep["efficiency_pct"][0] == float(first["efficiency"])
    assert sleep["bedtime_start"][0] == first["bedtime_start"][:16] + "+00:00"
    assert sleep["bedtime_end"][0] == first["bedtime_end"][:16] + "+00:00"
    for key, value in sleep.items():
        if isinstance(value, list):
            assert len(value) == 60, key


def test_naps_are_counted_per_night(rich: tuple[Path, float, Snapshot]) -> None:
    """The synthetic warehouse has a 40 minute nap every third night and none otherwise."""
    sleep = rich[2]["domains"]["sleep"]
    assert sleep["nap_count"][:4] == [1, 0, 0, 1]
    assert sleep["nap_min"][:4] == [40.0, 0.0, 0.0, 40.0]


def test_the_hypnogram_is_the_stored_phase_string_for_28_nights(
    rich: tuple[Path, float, Snapshot],
) -> None:
    """Codes 1 to 4 pass through unchanged for the latest 28 nights and are null before."""
    path, _now, document = rich
    sleep = document["domains"]["sleep"]
    assert sleep["hypnogram_step_min"] == 5
    hypnogram = sleep["hypnogram"]
    assert hypnogram[:32] == [None] * 32
    assert all(isinstance(item, str) for item in hypnogram[32:])
    assert hypnogram[-1] == _stored_night(path, 59)["sleep_phase_5_min"]
    assert set("".join(hypnogram[32:])) <= set("1234")


def test_the_sleep_window_is_oura_reported_minutes_from_midnight(
    rich: tuple[Path, float, Snapshot],
) -> None:
    """Offsets in seconds become minutes, and a day without a window stays null."""
    path, _now, document = rich
    sleep = document["domains"]["sleep"]
    connection = connect(path)
    raw = connection.execute("SELECT optimal_bedtime FROM sleep_time WHERE id = 'o0'").fetchone()
    missing = connection.execute("SELECT count(*) FROM sleep_time WHERE id = 'o7'").fetchone()
    connection.close()
    assert raw is not None and missing == (0,)
    window = json.loads(raw[0])
    assert sleep["oura_window_start_min"][0] == round(window["start_offset"] / 60)
    assert sleep["oura_window_end_min"][0] == round(window["end_offset"] / 60)
    assert sleep["oura_window_start_min"][7] is None
    assert sleep["oura_window_end_min"][7] is None


def test_the_sleep_domain_is_capped_and_inside_the_size_budget(
    long_history: tuple[Path, float],
) -> None:
    """At most 90 nights, a hypnogram only for 28, and the whole snapshot stays under 150 KB."""
    path, now = long_history
    document = _build(path, now)
    _assert_contract(document)
    sleep = document["domains"]["sleep"]
    assert sleep["n"] == 90
    assert sleep["days"][-1] == (FIRST_NIGHT + timedelta(days=MAX_WINDOW_NIGHTS + 9)).isoformat()
    assert sum(item is not None for item in sleep["hypnogram"]) == 28
    vitals = document["domains"]["night_vitals"]
    assert vitals["n"] == 90
    assert sum(item is not None for item in vitals["overnight_hr_bpm"]) == 14
    assert len(json.dumps(document).encode()) < 150_000


def test_a_sleep_domain_without_the_optional_facts_stays_valid(make_warehouse: Maker) -> None:
    """No efficiency, phase string, or window: those keys are absent, nothing becomes zero."""
    path, now = make_warehouse(20, with_hub=False)
    document = _build(path, now)
    _assert_contract(document)
    sleep = document["domains"]["sleep"]
    assert sleep["early"] is False and sleep["n"] == 20
    for key in ("efficiency_pct", "oura_window_start_min", "oura_window_end_min", "hypnogram"):
        assert key not in sleep
    assert all(value is not None for value in sleep["total_sleep_min"])


def test_a_phase_string_with_unknown_codes_is_dropped(make_warehouse: Maker) -> None:
    """Only codes 1 to 4 are a hypnogram. Anything else is missing, not repaired."""
    path, now = make_warehouse(12)
    connection = connect(path)
    connection.execute("UPDATE sleep SET sleep_phase_5_min = '12x4' WHERE id = 's11'")
    connection.close()
    document = _build(path, now)
    _assert_contract(document)
    sleep = document["domains"]["sleep"]
    assert sleep["early"] is True
    assert sleep["caption"] == "n 12 nights in this window. Early signal."
    assert sleep["hypnogram"][-1] is None
    assert sleep["hypnogram"][-2] is not None


def test_no_nights_give_no_domain(make_warehouse: Maker) -> None:
    """An empty warehouse has no hub data to carry."""
    path, now = make_warehouse(0)
    assert "domains" not in _build(path, now)


def _stored_vitals(path: Path, index: int) -> dict[str, Any]:
    connection = connect(path)
    try:
        cursor = connection.execute(
            "SELECT s.average_hrv, s.lowest_heart_rate, s.average_breath, s.heart_rate, s.hrv,"
            " s.bedtime_start, r.temperature_deviation, r.temperature_trend_deviation"
            " FROM sleep s JOIN daily_readiness r ON r.day = s.day WHERE s.id = ? AND r.id = ?",
            [f"s{index}", f"r{index}"],
        )
        names = [column[0] for column in cursor.description]
        return dict(zip(names, cursor.fetchone() or (), strict=True))
    finally:
        connection.close()


def test_the_night_vitals_domain_carries_the_stored_facts(
    rich: tuple[Path, float, Snapshot],
) -> None:
    """Each vital is the stored value of the primary night, with no naps and no score mixed in."""
    path, _now, document = rich
    vitals = document["domains"]["night_vitals"]
    assert vitals["id"] == "night_vitals"
    assert vitals["n"] == 60 and vitals["early"] is False
    assert vitals["caption"] == "n 60 nights in this window."
    assert vitals["days"] == document["domains"]["sleep"]["days"]
    stored = _stored_vitals(path, 0)
    assert vitals["average_hrv_ms"][0] == float(stored["average_hrv"])
    assert vitals["lowest_hr_bpm"][0] == float(stored["lowest_heart_rate"])
    assert vitals["average_breath"][0] == round(stored["average_breath"], 1)
    assert vitals["temperature_deviation_c"][0] == round(stored["temperature_deviation"], 2)
    assert vitals["temperature_trend_deviation_c"][0] == round(
        stored["temperature_trend_deviation"], 2
    )
    for key, value in vitals.items():
        if isinstance(value, list):
            assert len(value) == 60, key


def test_the_personal_band_is_the_quartile_range_of_the_nights(
    rich: tuple[Path, float, Snapshot],
) -> None:
    """The band edges are the first and third quartile of the carried values."""
    vitals = rich[2]["domains"]["night_vitals"]
    q1, _median, q3 = statistics.quantiles(vitals["average_hrv_ms"], n=4, method="inclusive")
    assert vitals["hrv_base_low"] == round(q1, 1)
    assert vitals["hrv_base_high"] == round(q3, 1)
    for prefix in ("hrv", "hr", "breath", "temp"):
        assert vitals[f"{prefix}_base_low"] < vitals[f"{prefix}_base_high"]


def test_a_band_needs_fourteen_nights_and_stays_null_before(make_warehouse: Maker) -> None:
    """With 13 nights every band is null. With 14 each metric has one."""
    path, now = make_warehouse(13)
    vitals = _build(path, now)["domains"]["night_vitals"]
    assert vitals["early"] is True
    for prefix in ("hrv", "hr", "breath", "temp"):
        assert vitals[f"{prefix}_base_low"] is None and vitals[f"{prefix}_base_high"] is None
    path, now = make_warehouse(14)
    document = _build(path, now)
    _assert_contract(document)
    vitals = document["domains"]["night_vitals"]
    assert vitals["early"] is False
    for prefix in ("hrv", "hr", "breath", "temp"):
        assert vitals[f"{prefix}_base_low"] is not None


def test_overnight_curves_cover_the_latest_14_nights_on_the_bedtime_axis(
    rich: tuple[Path, float, Snapshot],
) -> None:
    """Samples are the stored 5 minute items, start at the bedtime, and exist for 14 nights."""
    path, _now, document = rich
    vitals = document["domains"]["night_vitals"]
    assert vitals["overnight_step_s"] == 300
    assert [item is not None for item in vitals["overnight_hr_bpm"]] == [False] * 46 + [True] * 14
    assert [item is not None for item in vitals["overnight_hrv_ms"]] == [False] * 46 + [True] * 14
    stored = _stored_vitals(path, 59)
    series = json.loads(stored["heart_rate"])
    assert vitals["overnight_hr_bpm"][-1] == series["items"]
    assert vitals["overnight_hrv_ms"][-1] == json.loads(stored["hrv"])["items"]
    assert vitals["overnight_start"][-1] == document["domains"]["sleep"]["bedtime_start"][-1]
    assert vitals["overnight_start"][45] is None


def test_the_lowest_heart_rate_is_marked_at_the_time_of_the_lowest_sample(
    make_warehouse: Maker,
) -> None:
    """The marker is the first 5 minute sample with the lowest value, counted from the bedtime."""
    path, now = make_warehouse(20)
    connection = connect(path)
    items: list[int | None] = [None, 60, 58, 51, 52, 51, 57]
    connection.execute(
        "UPDATE sleep SET heart_rate = ? WHERE id = 's19'",
        [json.dumps({"interval": 300, "items": items, "timestamp": "2024-03-19T22:30:00+00:00"})],
    )
    connection.close()
    vitals = _build(path, now)["domains"]["night_vitals"]
    assert vitals["lowest_hr_at"][-1] == "2024-03-19T22:45+00:00"
    assert vitals["lowest_hr_at"][0] is not None


def test_a_series_that_is_not_a_5_minute_series_is_not_carried(make_warehouse: Maker) -> None:
    """A different interval, a broken string, or out of range samples are missing, not repaired."""
    path, now = make_warehouse(16)
    connection = connect(path)
    stamp = "2024-03-15T23:00:00+00:00"
    connection.execute(
        "UPDATE sleep SET heart_rate = ? WHERE id = 's15'",
        [json.dumps({"interval": 60, "items": [50, 51], "timestamp": stamp})],
    )
    connection.execute("UPDATE sleep SET hrv = 'not json' WHERE id = 's15'")
    connection.execute(
        "UPDATE sleep SET heart_rate = ? WHERE id = 's14'",
        [json.dumps({"interval": 300, "items": [50, 400, 0, 52], "timestamp": stamp})],
    )
    connection.close()
    document = _build(path, now)
    _assert_contract(document)
    vitals = document["domains"]["night_vitals"]
    assert vitals["overnight_hr_bpm"][-1] is None
    assert vitals["overnight_hrv_ms"][-1] is None
    assert vitals["overnight_hr_bpm"][-2] == [50, None, None, 52]
    assert vitals["lowest_hr_at"][-1] is None


def test_a_warehouse_without_vitals_still_gives_the_daily_facts(make_warehouse: Maker) -> None:
    """No breathing rate, series, or trend: those parts are null or absent, never zero."""
    path, now = make_warehouse(20, with_vitals=False)
    document = _build(path, now)
    _assert_contract(document)
    vitals = document["domains"]["night_vitals"]
    assert all(item is None for item in vitals["average_breath"])
    for key in (
        "temperature_trend_deviation_c",
        "lowest_hr_at",
        "overnight_start",
        "overnight_hr_bpm",
        "overnight_hrv_ms",
    ):
        assert key not in vitals
    assert all(item is not None for item in vitals["average_hrv_ms"])
    assert vitals["breath_base_low"] is None


def test_night_vitals_use_the_longest_long_sleep_of_a_day(make_warehouse: Maker) -> None:
    """A second, shorter long_sleep record of the same day does not replace the primary night."""
    path, now = make_warehouse(20)
    connection = connect(path)
    connection.execute(
        "INSERT INTO sleep (id, day, type, total_sleep_duration, average_hrv, lowest_heart_rate,"
        " average_breath, bedtime_start) VALUES ('extra', ?, 'long_sleep', 7300, 99, 99, 9.9, ?)",
        [FIRST_NIGHT + timedelta(days=19), "2024-03-19T22:00:00+00:00"],
    )
    connection.close()
    stored = _stored_vitals(path, 19)
    vitals = _build(path, now)["domains"]["night_vitals"]
    assert vitals["average_hrv_ms"][-1] == float(stored["average_hrv"])
    assert vitals["average_hrv_ms"][-1] != 99.0


def test_no_nights_give_no_vitals_domain(make_warehouse: Maker) -> None:
    """An empty warehouse has no hub data to carry."""
    path, now = make_warehouse(0)
    assert "domains" not in _build(path, now)


def test_the_full_90_night_fixture_with_both_domains_stays_inside_the_budget() -> None:
    """The committed 90 night snapshot carries sleep and night vitals and is far below 150 KB."""
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "api" / "detail_long_90.json"
    document = json.loads(fixture.read_text(encoding="utf-8"))
    assert set(document["domains"]) == {"sleep", "night_vitals"}
    assert document["domains"]["night_vitals"]["n"] == 90
    assert document["domains"]["sleep"]["n"] == 90
    size = len(json.dumps(document, separators=(",", ":")).encode())
    assert size < 100_000, size
    assert len(json.dumps(document["domains"]["night_vitals"]).encode()) < 25_000


def test_habit_tags_are_never_read(make_warehouse: Maker) -> None:
    """Tag codes, names, and comments cannot reach a snapshot."""
    path, now = make_warehouse(30)
    days = [FIRST_NIGHT + timedelta(days=offset) for offset in range(0, 30, 3)]
    add_tags(path, days, "tag_generic_habit_a")
    document = _build(path, now)
    _assert_contract(document)
    encoded = json.dumps(document).lower()
    for needle in ("habit a", "habit_a", "synthetic comment", "tag_generic"):
        assert needle not in encoded
    exposures = {test["exposure"] for test in _blocks(document)["forest"]["tests"]}
    assert exposures <= {"Any nap", "Late or long nap", "Steps above your median"}


def test_the_same_warehouse_gives_the_same_snapshot(make_warehouse: Maker) -> None:
    """The build is deterministic for fixed data and a fixed clock."""
    path, now = make_warehouse(20)
    assert _build(path, now) == _build(path, now)


def test_generated_at_and_slot_follow_the_clock(make_warehouse: Maker) -> None:
    """The timestamp is ISO 8601 with an offset, and the slot is the weekday or weekend one."""
    path, _ = make_warehouse(8)
    saturday = datetime(2024, 3, 16, 9, 30, 12, 345, tzinfo=UTC)
    document = WarehouseSnapshotBuilder(FakeClock(saturday.timestamp())).build(USER_A, path)
    assert document["generated_at"] == "2024-03-16T09:30:12+00:00"
    assert document["meta"]["slot"] == "weekend"
    monday = datetime(2024, 3, 11, 15, 0, tzinfo=UTC)
    document = WarehouseSnapshotBuilder(FakeClock(monday.timestamp())).build(USER_A, path)
    assert document["meta"]["slot"] == "weekday_evening"


def test_unusable_inputs_are_errors(tmp_path: Path) -> None:
    """A missing file, a missing table, and a naive clock fail loudly."""
    with pytest.raises(BriefError, match="missing"):
        WarehouseSnapshotBuilder(FakeClock()).build(USER_A, tmp_path / "absent.duckdb")
    bare = tmp_path / "bare.duckdb"
    connection = connect(bare)
    connection.execute("CREATE TABLE sleep (id VARCHAR)")
    connection.close()
    with pytest.raises(SchemaError):
        WarehouseSnapshotBuilder(FakeClock()).build(USER_A, bare)
    with pytest.raises(BriefError, match="timezone-aware"):
        build_snapshot(bare, ZoneInfo("UTC"), now=datetime(2024, 3, 1))


def test_a_document_that_breaks_a_rule_is_not_returned(
    make_warehouse: Maker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The validator runs inside the builder, so a bad block never reaches the store."""
    path, now = make_warehouse(6)
    bad: Snapshot = {
        "schema_version": "1",
        "stale": False,
        "meta": {"slot": "weekend", "quiet": True},
        "verdict": {"mode": "hold", "line": "x"},
        "blocks": [{"type": "line", "id": "fatigue", "n": 1, "early": True, "headers": []}],
    }
    monkeypatch.setattr(
        "oura_lab.backend.snapshot_builder.build_snapshot", lambda *args, **kwargs: bad
    )
    with pytest.raises(SnapshotBuildError, match="table-like"):
        _build(path, now)


def _sync_world(nights: int, tmp_path: Path) -> tuple[World, FakeAPI, Any, Path]:
    world = World()
    world.seed_user(USER_A, warehouse=False)
    world.table.release_lease(USER_A, "owner")
    path = tmp_path / "seed.duckdb"
    if nights:
        last = write_warehouse(path, nights)
        world.clock.advance(clock_after(last) - world.clock.now())
        world.snapshots.upload_warehouse(USER_A, path)
    api = FakeAPI()
    deps = replace(
        world.sync(api.transport, api.sleep), builder=WarehouseSnapshotBuilder(world.clock)
    )
    return world, api, deps, path


def test_a_sync_with_no_data_stores_the_empty_snapshot(tmp_path: Path) -> None:
    """First sync of a new user: the warehouse is empty and the API serves the empty snapshot."""
    world, _api, deps, _path = _sync_world(0, tmp_path)
    assert handler({"sub": USER_A}, deps) == {"status": "ok"}
    stored = world.snapshots.read_latest(USER_A)
    assert stored is not None
    _assert_contract(stored)
    assert _blocks(stored)["fatigue"]["n"] == 0
    response = api_read.handler(event("GET /v1/snapshot/latest"), world.api_read())
    assert check(response, 200, "snapshot.schema.json") == stored


def test_a_sync_over_a_stored_warehouse_stores_the_real_snapshot(tmp_path: Path) -> None:
    """The sync job builds from the downloaded warehouse and the read handler returns it."""
    world, _api, deps, _path = _sync_world(30, tmp_path)
    assert handler({"sub": USER_A}, deps) == {"status": "ok"}
    stored = world.snapshots.read_latest(USER_A)
    assert stored is not None
    _assert_contract(stored)
    assert _blocks(stored)["fatigue"]["n"] == 30
    assert world.snapshots.version_count(keys.warehouse_key(USER_A)) == 2
    response = api_read.handler(event("GET /v1/snapshot/latest"), world.api_read())
    assert check(response, 200, "snapshot.schema.json") == stored


def test_a_failed_build_marks_the_user_in_error_and_writes_no_snapshot(tmp_path: Path) -> None:
    """A validator failure is an invocation error, and the previous snapshot stays."""
    world, _api, deps, _path = _sync_world(10, tmp_path)
    before = world.snapshots.read_latest(USER_A)

    class Broken:
        def build(self, sub: object, warehouse: Path) -> dict[str, object]:
            raise SnapshotBuildError("synthetic")

    with pytest.raises(SnapshotBuildError):
        handler({"sub": USER_A}, replace(deps, builder=Broken()))
    assert world.snapshots.read_latest(USER_A) == before
    user = world.table.get_user(USER_A)
    assert user is not None and user.sync_state == "error" and user.stale is True
