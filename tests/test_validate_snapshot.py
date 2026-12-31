"""Planted violations for the snapshot validator."""

from __future__ import annotations

import json
from pathlib import Path

from tests.generate_api_fixtures import fixtures

from oura_lab.brief.indices import cusum_shift
from oura_lab.validate import Rules, validate_snapshot

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "api"


def _derived() -> dict[str, object]:
    payload = json.loads((FIXTURES / "detail_derived.json").read_text(encoding="utf-8"))
    assert isinstance(payload, dict)
    return payload


def _block(payload: dict[str, object], block_id: str) -> dict[str, object]:
    blocks = payload["blocks"]
    assert isinstance(blocks, list)
    for item in blocks:
        assert isinstance(item, dict)
        if item["id"] == block_id:
            return item
    raise AssertionError(block_id)


def test_committed_snapshots_pass() -> None:
    """Every API fixture, including the older ones, passes the snapshot rules."""
    for name, payload in fixtures().items():
        if name.startswith(("status_", "consent_")):
            continue
        result = validate_snapshot(payload)
        assert result.ok, (name, [issue.message for issue in result.issues])


def test_fixture_regime_matches_cusum() -> None:
    """The fatigue regime is cusum_shift on the present values, or the key is absent."""
    names = {
        "detail_derived.json",
        "detail_derived_early.json",
        "detail_long_90.json",
        "detail_sparse.json",
    }
    for name, payload in fixtures().items():
        if name not in names:
            continue
        assert isinstance(payload, dict)
        fatigue = _block(payload, "fatigue")
        index = fatigue["index"]
        assert isinstance(index, list)
        present_at = [position for position, item in enumerate(index) if item is not None]
        present = [float(index[position]) for position in present_at]
        shift = cusum_shift(present)
        if shift is None:
            assert "regime" not in fatigue
            continue
        direction, onset = shift
        assert fatigue["regime"] == {"dir": direction, "i": present_at[onset]}


def test_fixture_balance_is_recovery_minus_stress() -> None:
    """Present nights store balance as recovery minus stress. A gap clears all three."""
    names = {
        "detail_derived.json",
        "detail_derived_early.json",
        "detail_long_90.json",
        "detail_sparse.json",
    }
    for name, payload in fixtures().items():
        if name not in names:
            continue
        assert isinstance(payload, dict)
        block = _block(payload, "stress_balance")
        stress = block["stress_min"]
        recovery = block["recovery_min"]
        balance = block["balance"]
        assert isinstance(stress, list)
        assert isinstance(recovery, list)
        assert isinstance(balance, list)
        assert len(stress) == len(recovery) == len(balance)
        for high, restored, net in zip(stress, recovery, balance, strict=True):
            if high is None:
                assert restored is None
                assert net is None
                continue
            assert isinstance(high, int | float)
            assert float(high) >= 0.0
            if restored is None:
                assert net is None
                continue
            assert isinstance(restored, int | float)
            assert float(restored) >= 0.0
            assert net == round(float(restored) - float(high), 4)


def test_heatmap_label_keeps_its_series_id() -> None:
    """A heatmap label id is accepted. The same name on a block key is not."""
    labeled = _derived()
    heatmap = _block(labeled, "lagmap")
    labels = heatmap.get("labels")
    assert isinstance(labels, dict)
    labels["steps"] = "steps"
    assert validate_snapshot(labeled).ok

    blocked = _derived()
    _block(blocked, "fatigue")["steps"] = 1
    blocked_result = validate_snapshot(blocked)
    assert any("steps" in issue.message for issue in blocked_result.issues)


def test_old_forest_with_n_below_14_stays_valid() -> None:
    """chart_forest_one has n 10 and early false, and it has no new key."""
    payload = fixtures()["chart_forest_one.json"]
    assert validate_snapshot(payload).ok


def test_planted_snapshot_violations() -> None:
    """Each new rule fails on one planted change."""
    table = _derived()
    _block(table, "fatigue")["headers"] = ["a"]
    table_result = validate_snapshot(table)
    assert any("table-like" in issue.message for issue in table_result.issues)

    metric = _derived()
    _block(metric, "fatigue")["score"] = 1
    metric_result = validate_snapshot(metric)
    assert any("Oura app field" in issue.message for issue in metric_result.issues)

    low_n = _derived()
    fatigue = _block(low_n, "fatigue")
    fatigue["n"] = 9
    fatigue["early"] = False
    low_result = validate_snapshot(low_n)
    assert any("early must be true" in issue.message for issue in low_result.issues)

    short_band = _derived()
    series = _block(short_band, "series")
    series["index"] = [0.1] * 10
    series["days"] = [f"2024-06-{day:02d}" for day in range(1, 11)]
    series["n"] = 10
    series["early"] = True
    band_result = validate_snapshot(short_band)
    assert any("14 present" in issue.message for issue in band_result.issues)

    swapped = _derived()
    swapped_series = _block(swapped, "series")
    swapped_series["base_low"], swapped_series["base_high"] = (
        swapped_series["base_high"],
        swapped_series["base_low"],
    )
    order_result = validate_snapshot(swapped)
    assert any("base_low below base_high" in issue.message for issue in order_result.issues)

    bad_mode = _derived()
    _block(bad_mode, "fatigue")["modes"] = ["hold", "sleep"]
    mode_result = validate_snapshot(bad_mode)
    assert any("mode outside" in issue.message for issue in mode_result.issues)

    bad_ramp = _derived()
    _block(bad_ramp, "bands")["ramp_order"] = ["band-a"]
    ramp_result = validate_snapshot(bad_ramp)
    assert any("ramp_order" in issue.message for issue in ramp_result.issues)

    bad_level = _derived()
    _block(bad_level, "forest")["ci_level"] = 1
    level_result = validate_snapshot(bad_level)
    assert any("ci_level" in issue.message for issue in level_result.issues)

    bad_time = _derived()
    bad_time["generated_at"] = "2024-06-28T08:00:00"
    time_result = validate_snapshot(bad_time)
    assert any("offset" in issue.message for issue in time_result.issues)

    bad_ranges = _derived()
    bad_ranges["ranges"] = {"fatigue": [90, 7]}
    range_result = validate_snapshot(bad_ranges)
    assert any("ascending" in issue.message for issue in range_result.issues)

    bad_week = _derived()
    _block(bad_week, "stress_balance")["weekday_n"] = [1, 2, 3]
    week_result = validate_snapshot(bad_week)
    assert any("7 entries" in issue.message for issue in week_result.issues)

    bad_align = _derived()
    _block(bad_align, "fatigue")["ewma"] = [0.1]
    align_result = validate_snapshot(bad_align)
    assert any("align with days" in issue.message for issue in align_result.issues)

    causal = _derived()
    _block(causal, "fatigue")["caption"] = "This causes the index."
    causal_result = validate_snapshot(causal)
    assert any("causal" in issue.message for issue in causal_result.issues)

    ungrounded = _derived()
    _block(ungrounded, "fatigue")["caption"] = "n 999 nights in this window."
    number_result = validate_snapshot(ungrounded)
    assert any("not in the block" in issue.message for issue in number_result.issues)


def test_remaining_snapshot_edges() -> None:
    """The other failure branches of the snapshot rules."""
    missing_n = _derived()
    del _block(missing_n, "fatigue")["n"]
    missing_result = validate_snapshot(missing_n)
    assert any("at least 1" in issue.message for issue in missing_result.issues)

    one_side = _derived()
    del _block(one_side, "series")["base_high"]
    side_result = validate_snapshot(one_side)
    assert any("both base_low and base_high" in issue.message for issue in side_result.issues)

    bad_modes = _derived()
    _block(bad_modes, "fatigue")["modes"] = "hold"
    mode_result = validate_snapshot(bad_modes)
    assert any("modes must be a list" in issue.message for issue in mode_result.issues)

    bad_ramp = _derived()
    _block(bad_ramp, "bands")["ramp_order"] = "band-a"
    assert any("ramp_order" in issue.message for issue in validate_snapshot(bad_ramp).issues)

    mixed_series = _derived()
    series = _block(mixed_series, "bands")["series"]
    assert isinstance(series, list)
    series.append("not-a-band")
    assert isinstance(series[0], dict)
    series[0]["name"] = "other"
    mixed_result = validate_snapshot(mixed_series)
    assert any("ramp_order" in issue.message for issue in mixed_result.issues)

    no_index = _derived()
    del _block(no_index, "series")["index"]
    assert any("14 present" in issue.message for issue in validate_snapshot(no_index).issues)

    odd_labels = _derived()
    _block(odd_labels, "lagmap")["labels"] = {"hrv": 1}
    odd_tests = _block(odd_labels, "forest")["tests"]
    assert isinstance(odd_tests, list)
    odd_tests.append("not-a-test")
    assert validate_snapshot(odd_labels).ok

    bad_time = _derived()
    bad_time["generated_at"] = 1
    assert any("must be a string" in issue.message for issue in validate_snapshot(bad_time).issues)

    bad_iso = _derived()
    bad_iso["generated_at"] = "not-a-date"
    assert any("offset" in issue.message for issue in validate_snapshot(bad_iso).issues)

    bad_ranges = _derived()
    bad_ranges["ranges"] = ["7"]
    range_result = validate_snapshot(bad_ranges)
    assert any("ranges must be an object" in issue.message for issue in range_result.issues)

    short_ranges = _derived()
    short_ranges["ranges"] = {"fatigue": []}
    assert any("ascending" in issue.message for issue in validate_snapshot(short_ranges).issues)

    float_ranges = _derived()
    float_ranges["ranges"] = {"fatigue": [7.5]}
    assert any("ascending" in issue.message for issue in validate_snapshot(float_ranges).issues)

    bad_week = _derived()
    _block(bad_week, "stress_balance")["weekday_mean"] = "monday"
    assert any("7 entries" in issue.message for issue in validate_snapshot(bad_week).issues)

    dose = _derived()
    _block(dose, "fatigue")["caption"] = "increase the dose"
    assert any("dose" in issue.message for issue in validate_snapshot(dose).issues)

    dashed = _derived()
    _block(dashed, "fatigue")["title"] = "Index \u2014 synthetic"
    assert any("long dash" in issue.message for issue in validate_snapshot(dashed).issues)

    labeled = _derived()
    _block(labeled, "fatigue")["caption"] = "See habit-a."
    labeled_rules = Rules(sensitive_labels=("habit-a",))
    labeled_result = validate_snapshot(labeled, rules=labeled_rules)
    assert any("sensitive" in issue.message for issue in labeled_result.issues)

    assert not validate_snapshot(["not", "a", "snapshot"]).ok
    broken = _derived()
    blocks = broken["blocks"]
    assert isinstance(blocks, list)
    blocks[0] = "not-a-block"
    assert any("must be an object" in issue.message for issue in validate_snapshot(broken).issues)


def _sleep() -> dict[str, object]:
    domains = _derived()["domains"]
    assert isinstance(domains, dict)
    domain = domains["sleep"]
    assert isinstance(domain, dict)
    return domain


def _with_domain(domain: dict[str, object]) -> dict[str, object]:
    payload = _derived()
    payload["domains"] = {"sleep": domain}
    return payload


def _messages(domain: dict[str, object]) -> list[str]:
    return [issue.message for issue in validate_snapshot(_with_domain(domain)).issues]


def test_sleep_domain_fixtures_pass_and_carry_the_hub_keys() -> None:
    """The hub domain is valid as committed, and the validator reads it."""
    sleep = _sleep()
    assert validate_snapshot(_with_domain(sleep)).ok
    assert sleep["id"] == "sleep"
    assert sleep["hypnogram_step_min"] == 5


def test_a_domain_cannot_carry_a_key_outside_the_hub_contract() -> None:
    """ADR 0019: the key list is closed, and app field names stay forbidden."""
    extra = _sleep()
    extra["resting_note"] = [1]
    assert any("resting_note" in message for message in _messages(extra))

    scored = _sleep()
    scored["score"] = [80] * len(scored["days"])  # type: ignore[arg-type]
    messages = _messages(scored)
    assert any("duplicates an Oura app field" in message for message in messages)
    assert any("not in the hub contract" in message for message in messages)

    renamed = _sleep()
    renamed["efficiency"] = [90] * len(renamed["days"])  # type: ignore[arg-type]
    assert any("duplicates an Oura app field" in message for message in _messages(renamed))

    table = _sleep()
    table["headers"] = ["a"]
    assert any("table-like" in message for message in _messages(table))


def test_unknown_domains_and_shapes_are_rejected() -> None:
    """Only listed domains, as objects, are accepted."""
    payload = _derived()
    payload["domains"] = {"cardio": _sleep()}
    assert any("unknown hub domain" in i.message for i in validate_snapshot(payload).issues)
    payload["domains"] = {"sleep": []}
    assert any("must be an object" in i.message for i in validate_snapshot(payload).issues)
    payload["domains"] = []
    assert any("domains must be an object" in i.message for i in validate_snapshot(payload).issues)


def test_sleep_domain_arrays_align_and_stay_in_range() -> None:
    """A short array, an impossible value, and a missing series each fail."""
    short = _sleep()
    short["deep_min"] = [30.0]
    assert any("deep_min must align" in message for message in _messages(short))

    wild = _sleep()
    wild["efficiency_pct"][0] = 140.0  # type: ignore[index]
    assert any("efficiency_pct has a value" in message for message in _messages(wild))

    missing = _sleep()
    del missing["latency_min"]
    assert any("missing latency_min" in message for message in _messages(missing))

    negative = _sleep()
    negative["total_sleep_min"][0] = -5.0  # type: ignore[index]
    assert any("total_sleep_min has a value" in message for message in _messages(negative))

    wrong_id = _sleep()
    wrong_id["id"] = "rest"
    assert any("id 'sleep'" in message for message in _messages(wrong_id))


def test_sleep_domain_days_and_clock_values_are_checked() -> None:
    """Days are ascending ISO dates, at most 90, and bedtimes carry an offset."""
    unordered = _sleep()
    days = list(unordered["days"])  # type: ignore[call-overload]
    days[0], days[1] = days[1], days[0]
    unordered["days"] = days
    assert any("ascending and unique" in message for message in _messages(unordered))

    bad_day = _sleep()
    bad_day["days"][0] = "June 1"  # type: ignore[index]
    assert any("ISO dates" in message for message in _messages(bad_day))

    naive = _sleep()
    naive["bedtime_start"][0] = "2024-05-31T22:15:00"  # type: ignore[index]
    assert any("with an offset" in message for message in _messages(naive))

    long_window = _sleep()
    count = 91
    long_window["days"] = [f"2024-{1 + i // 28:02d}-{1 + i % 28:02d}" for i in range(count)]
    assert any("more than 90 nights" in message for message in _messages(long_window))


def test_sleep_hypnogram_rules() -> None:
    """Codes 1 to 4, a 5 minute step, one string per night, and only the latest 28 nights."""
    odd = _sleep()
    odd["hypnogram"][-1] = "1253"  # type: ignore[index]
    assert any("codes must be 1 to 4" in message for message in _messages(odd))

    old = _sleep()
    old["days"] = [f"2024-05-{day:02d}" for day in range(20, 30)] + list(old["days"])  # type: ignore[call-overload]
    for key, value in list(old.items()):
        if isinstance(value, list) and key != "days":
            old[key] = [None] * 10 + value
    old["hypnogram"][0] = "1212"  # type: ignore[index]
    assert any("latest 28 nights" in message for message in _messages(old))

    step = _sleep()
    step["hypnogram_step_min"] = 30
    assert any("step_min must be 5" in message for message in _messages(step))

    short = _sleep()
    short["hypnogram"] = ["1212"]
    assert any("hypnogram must align" in message for message in _messages(short))

    oversized = _sleep()
    oversized["hypnogram"][-1] = "1" * 289  # type: ignore[index]
    assert any("codes must be 1 to 4" in message for message in _messages(oversized))


def test_sleep_domain_still_obeys_the_language_rules() -> None:
    """A causal caption fails in a domain as it does in a block, and n of 0 is invalid."""
    causal = _sleep()
    causal["caption"] = "Late bedtime causes a short night."
    assert _messages(causal)

    empty = _sleep()
    empty["n"] = 0
    assert any("n must be" in message or "n " in message for message in _messages(empty))

    early = _sleep()
    early["n"] = 9
    early["early"] = False
    assert any("early must be true" in message for message in _messages(early))


def _vitals() -> dict[str, object]:
    domains = json.loads((FIXTURES / "detail_long_90.json").read_text(encoding="utf-8"))["domains"]
    assert isinstance(domains, dict)
    domain = domains["night_vitals"]
    assert isinstance(domain, dict)
    return domain


def _vitals_messages(domain: dict[str, object]) -> list[str]:
    payload = json.loads((FIXTURES / "detail_long_90.json").read_text(encoding="utf-8"))
    payload["domains"] = {"night_vitals": domain}
    return [issue.message for issue in validate_snapshot(payload).issues]


def test_night_vitals_fixtures_pass_with_both_domains() -> None:
    """The long fixture carries sleep and night vitals, and the vitals keep the hub shape."""
    payload = json.loads((FIXTURES / "detail_long_90.json").read_text(encoding="utf-8"))
    assert set(payload["domains"]) == {"sleep", "night_vitals", "activity", "heart"}
    assert validate_snapshot(payload).ok
    vitals = _vitals()
    assert vitals["overnight_step_s"] == 300
    assert _vitals_messages(vitals) == []


def test_night_vitals_key_list_is_closed_and_app_names_stay_forbidden() -> None:
    """A score, a plain app field, or an unlisted key is rejected in the vitals domain."""
    extra = _vitals()
    extra["stress_note"] = [1]
    assert any("stress_note" in message for message in _vitals_messages(extra))

    app_field = _vitals()
    app_field["temperature_deviation"] = [0.1] * len(app_field["days"])  # type: ignore[arg-type]
    messages = _vitals_messages(app_field)
    assert any("duplicates an Oura app field" in message for message in messages)

    scored = _vitals()
    scored["readiness_score"] = [80] * len(scored["days"])  # type: ignore[arg-type]
    assert _vitals_messages(scored)


def test_night_vitals_series_align_and_stay_in_range() -> None:
    """A short series, an impossible value, or a wrong id fails."""
    short = _vitals()
    short["average_hrv_ms"] = short["average_hrv_ms"][:-1]  # type: ignore[index]
    assert any("average_hrv_ms" in message for message in _vitals_messages(short))

    wild = _vitals()
    wild["lowest_hr_bpm"][3] = 400.0  # type: ignore[index]
    assert any("lowest_hr_bpm has a value" in message for message in _vitals_messages(wild))

    cold = _vitals()
    cold["temperature_deviation_c"][3] = -40.0  # type: ignore[index]
    assert any("temperature_deviation_c" in message for message in _vitals_messages(cold))

    wrong = _vitals()
    wrong["id"] = "sleep"
    assert any("id 'night_vitals'" in message for message in _vitals_messages(wrong))


def test_night_vitals_band_needs_a_real_range_and_fourteen_values() -> None:
    """The band is a pair with low below high, and only with 14 present values."""
    inverted = _vitals()
    inverted["hrv_base_low"], inverted["hrv_base_high"] = (
        inverted["hrv_base_high"],
        inverted["hrv_base_low"],
    )
    assert any("hrv_base_low below" in message for message in _vitals_messages(inverted))

    half = _vitals()
    half["hr_base_high"] = None
    assert any("hr_base_low below" in message for message in _vitals_messages(half))

    thin = _vitals()
    thin["average_breath"] = [None] * (len(thin["days"]) - 5) + [14.0] * 5  # type: ignore[arg-type]
    assert any("breath band needs 14" in message for message in _vitals_messages(thin))


def test_night_vitals_overnight_rules() -> None:
    """Only the latest 14 nights, 300 s steps, ranged integer samples, and a start time."""
    old = _vitals()
    old["overnight_hr_bpm"][0] = [50, 51]  # type: ignore[index]
    assert any("latest 14 nights" in message for message in _vitals_messages(old))

    step = _vitals()
    step["overnight_step_s"] = 60
    assert any("must be 300" in message for message in _vitals_messages(step))

    sample = _vitals()
    sample["overnight_hrv_ms"][-1] = [40, 900]  # type: ignore[index]
    assert any("invalid sample list" in message for message in _vitals_messages(sample))

    fractional = _vitals()
    fractional["overnight_hr_bpm"][-1] = [50.5, 51]  # type: ignore[index]
    assert any("invalid sample list" in message for message in _vitals_messages(fractional))

    oversized = _vitals()
    oversized["overnight_hr_bpm"][-1] = [55] * 289  # type: ignore[index]
    assert any("invalid sample list" in message for message in _vitals_messages(oversized))

    unstarted = _vitals()
    unstarted["overnight_start"][-1] = None  # type: ignore[index]
    assert any("needs overnight_start" in message for message in _vitals_messages(unstarted))

    naive = _vitals()
    naive["lowest_hr_at"][-1] = "2024-03-19T23:45"  # type: ignore[index]
    assert _vitals_messages(naive)


def test_a_vitals_domain_without_the_optional_parts_still_passes() -> None:
    """Older snapshots with only the daily facts are valid: no series, no trend, no time."""
    lean = _vitals()
    for key in (
        "overnight_step_s",
        "overnight_start",
        "overnight_hr_bpm",
        "overnight_hrv_ms",
        "lowest_hr_at",
        "temperature_trend_deviation_c",
    ):
        del lean[key]
    assert _vitals_messages(lean) == []


def _activity(fixture: str = "detail_long_90.json") -> dict[str, object]:
    domains = json.loads((FIXTURES / fixture).read_text(encoding="utf-8"))["domains"]
    assert isinstance(domains, dict)
    domain = domains["activity"]
    assert isinstance(domain, dict)
    return domain


def _activity_messages(domain: dict[str, object]) -> list[str]:
    payload = json.loads((FIXTURES / "detail_long_90.json").read_text(encoding="utf-8"))
    payload["domains"] = {"activity": domain}
    return [issue.message for issue in validate_snapshot(payload).issues]


def test_activity_fixtures_pass_with_and_without_the_optional_parts() -> None:
    """The long fixture carries every part. The sparse one carries the activity series only."""
    full = _activity()
    assert _activity_messages(full) == []
    assert full["partial_day"] == full["days"][-1]  # type: ignore[index]
    sparse = _activity("detail_sparse.json")
    assert _activity_messages(sparse) == []
    for key in ("stress_min", "stress_summary", "resilience_level", "rest_mode_periods"):
        assert key not in sparse
        assert key in full
    assert "class_5_min" not in sparse


def test_activity_key_list_is_closed_and_app_names_stay_forbidden() -> None:
    """A score, an app field name, a stress curve, or an unlisted key is rejected."""
    extra = _activity()
    extra["stress_curve"] = [1]
    assert any("stress_curve" in message for message in _activity_messages(extra))

    app_field = _activity()
    app_field["steps"] = [100] * len(app_field["days"])  # type: ignore[arg-type]
    assert any("duplicates an Oura app field" in m for m in _activity_messages(app_field))

    scored = _activity()
    scored["activity_score"] = [80] * len(scored["days"])  # type: ignore[arg-type]
    assert _activity_messages(scored)


def test_activity_series_align_stay_in_range_and_hold_whole_numbers() -> None:
    """A short series, an impossible value, a fraction of a step, or a wrong id fails."""
    short = _activity()
    short["step_count"] = short["step_count"][:-1]  # type: ignore[index]
    assert any("step_count must align" in message for message in _activity_messages(short))

    wild = _activity()
    wild["high_min"][3] = 2000.0  # type: ignore[index]
    assert any("high_min has a value" in message for message in _activity_messages(wild))

    fraction = _activity()
    fraction["step_count"][3] = 100.5  # type: ignore[index]
    assert any("whole numbers" in message for message in _activity_messages(fraction))

    wrong = _activity()
    wrong["id"] = "stress"
    assert any("id 'activity'" in message for message in _activity_messages(wrong))

    missing = _activity()
    del missing["total_kcal"]
    assert any("missing total_kcal" in message for message in _activity_messages(missing))


def test_activity_days_run_without_a_gap_and_partial_day_is_the_last() -> None:
    """A skipped calendar day or a partial day that is not the last day fails."""
    gap = _activity()
    days = list(gap["days"])  # type: ignore[call-overload]
    days[5] = days[6]
    gap["days"] = days
    assert _activity_messages(gap)

    skipped = _activity()
    skipped_days = list(skipped["days"])  # type: ignore[call-overload]
    skipped_days[10] = "2025-01-01"
    skipped["days"] = skipped_days
    assert any("without a gap" in message for message in _activity_messages(skipped))

    partial = _activity()
    partial["partial_day"] = partial["days"][0]  # type: ignore[index]
    assert any("partial_day" in message for message in _activity_messages(partial))


def test_activity_stress_is_a_daily_summary_with_known_labels() -> None:
    """Minutes come as a pair, a label needs minutes, and only Oura's three labels pass."""
    lone = _activity()
    del lone["recovery_min"]
    assert any("together" in message for message in _activity_messages(lone))

    orphan = _activity()
    del orphan["stress_min"]
    del orphan["recovery_min"]
    assert any("stress_summary needs" in message for message in _activity_messages(orphan))

    label = _activity()
    label["stress_summary"][2] = "calm"  # type: ignore[index]
    assert any("stress_summary has a label" in message for message in _activity_messages(label))

    level = _activity()
    level["resilience_level"][2] = "great"  # type: ignore[index]
    assert any("resilience_level has a label" in m for m in _activity_messages(level))

    minutes = _activity()
    minutes["stress_min"][2] = 1500.0  # type: ignore[index]
    assert any("stress_min has a value" in message for message in _activity_messages(minutes))


def test_activity_rest_mode_periods_are_dates_with_an_optional_end() -> None:
    """An open period has a null end. An inverted, extra-key, empty, or text period fails."""
    open_period = _activity()
    open_period["rest_mode_periods"] = [{"start": "2024-06-20", "end": None}]
    assert _activity_messages(open_period) == []

    inverted = _activity()
    inverted["rest_mode_periods"] = [{"start": "2024-06-20", "end": "2024-06-18"}]
    assert any("end before they start" in message for message in _activity_messages(inverted))

    extra = _activity()
    extra["rest_mode_periods"] = [{"start": "2024-06-20", "end": None, "note": "x"}]
    assert any("start and end only" in message for message in _activity_messages(extra))

    empty = _activity()
    empty["rest_mode_periods"] = []
    assert any("1 to 20" in message for message in _activity_messages(empty))

    text = _activity()
    text["rest_mode_periods"] = [{"start": "soon", "end": None}]
    assert any("ISO dates" in message for message in _activity_messages(text))


def test_activity_day_curve_rules() -> None:
    """Only the latest 14 days, 5 minute steps from 04:00, codes 0 to 5, at most 288 steps."""
    old = _activity()
    old["class_5_min"][0] = "1234"  # type: ignore[index]
    assert any("latest 14 days" in message for message in _activity_messages(old))

    step = _activity()
    step["class_step_min"] = 10
    assert any("class_step_min must be 5" in message for message in _activity_messages(step))

    start = _activity()
    start["class_start_min"] = 0
    assert any("class_start_min must be 240" in m for m in _activity_messages(start))

    code = _activity()
    code["class_5_min"][-1] = "0126"  # type: ignore[index]
    assert any("codes must be 0 to 5" in message for message in _activity_messages(code))

    long = _activity()
    long["class_5_min"][-1] = "1" * 289  # type: ignore[index]
    assert any("codes must be 0 to 5" in message for message in _activity_messages(long))

    lone = _activity()
    del lone["class_5_min"]
    assert any("class_5_min must align" in message for message in _activity_messages(lone))


def _heart(fixture: str = "detail_long_90.json") -> dict[str, object]:
    domains = json.loads((FIXTURES / fixture).read_text(encoding="utf-8"))["domains"]
    assert isinstance(domains, dict)
    domain = domains["heart"]
    assert isinstance(domain, dict)
    return domain


def _heart_messages(domain: dict[str, object]) -> list[str]:
    payload = json.loads((FIXTURES / "detail_long_90.json").read_text(encoding="utf-8"))
    payload["domains"] = {"heart": domain}
    return [issue.message for issue in validate_snapshot(payload).issues]


def test_heart_fixtures_pass_with_and_without_the_optional_parts() -> None:
    """The long fixture carries workouts, sessions and the curve. Sparse carries the range."""
    full = _heart()
    assert _heart_messages(full) == []
    sparse = _heart("detail_sparse.json")
    assert _heart_messages(sparse) == []
    for key in ("workouts", "sessions", "hr_5_min"):
        assert key not in sparse
        assert key in full


def test_heart_key_list_is_closed() -> None:
    """An unlisted key, a gap in days, or a float bpm is rejected."""
    extra = _heart()
    extra["heart_score"] = [1]
    assert any("heart_score" in message for message in _heart_messages(extra))

    gap = _heart()
    days = list(gap["days"])  # type: ignore[arg-type]
    days[1] = "2024-06-10"
    gap["days"] = days
    assert any("without a gap" in message for message in _heart_messages(gap))

    floating = _heart()
    series = list(floating["hr_min_bpm"])  # type: ignore[arg-type]
    series[0] = 60.5
    floating["hr_min_bpm"] = series
    assert any("whole numbers" in message for message in _heart_messages(floating))
