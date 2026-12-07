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
