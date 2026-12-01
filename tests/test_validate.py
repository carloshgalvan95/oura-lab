"""Each brief rule fails on a synthetic document when that rule is broken.

The fixture is invented. Placeholder words stand in for private labels.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from oura_lab.validate import (
    DEFAULT_APP_METRICS,
    RULES_FILE_ENV,
    DocumentError,
    Rules,
    RulesError,
    endpoint_field_names,
    lint_canvas,
    lint_canvas_file,
    load_rules,
    parse_brief,
    validate_document,
    validate_file,
)

FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_valid_brief.json"
CANVAS = 'const label = "Stable notable";\nconst DATA = {"slot":"am"} as unknown as Brief;\n'


def _brief() -> dict[str, Any]:
    loaded: object = json.loads(FIXTURE.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise AssertionError("fixture must be an object")
    copied: object = copy.deepcopy(loaded)
    if not isinstance(copied, dict):
        raise AssertionError("fixture must be an object")
    return copied


def _messages(document: object, **kwargs: Any) -> list[str]:
    result = validate_document(document, **kwargs)
    return [issue.message for issue in result.issues]


def _assert_issue(document: object, snippet: str, **kwargs: Any) -> None:
    messages = _messages(document, **kwargs)
    assert messages, "expected a rule failure"
    assert any(snippet in message for message in messages)


def test_synthetic_fixture_is_a_valid_brief() -> None:
    """The committed fixture parses and satisfies every rule."""
    document = _brief()
    assert validate_document(document).ok
    assert validate_file(FIXTURE, environ={}).ok
    brief = parse_brief(document)
    assert brief.meta.slot == "morning"
    assert brief.meta.quiet is False
    assert brief.verdict.mode == "hold"
    assert brief.verdict.line == "The synthetic series stayed level."
    assert brief.registry[0].id == "chart-balance"
    assert brief.registry[0].cls == "balance"
    assert brief.registry[0].metric == "lagged_balance"
    assert brief.registry[0].n == 20
    assert brief.registry[0].early is False
    assert brief.blocks[0]["value"] == pytest.approx(1.25)
    assert brief.angles[0].fingerprint == "fp-1"
    assert brief.angles[0].title == "A level synthetic series"
    assert brief.chat == (
        "Window value 1.25 over n of 20.",
        "The brief stays on hold.",
    )
    assert brief.candidates[0].novelty == pytest.approx(0.4)
    assert brief.candidates[0].evidence == {"value": 1.25, "n": 20}


def test_default_app_metrics_are_real_endpoint_fields() -> None:
    """The default denylist is a subset of the API columns in this package."""
    assert DEFAULT_APP_METRICS
    assert DEFAULT_APP_METRICS <= endpoint_field_names()
    assert "steps" in DEFAULT_APP_METRICS
    assert "email" not in DEFAULT_APP_METRICS


def test_a_non_object_brief_is_rejected() -> None:
    """A list is not a brief object."""
    result = validate_document([])
    assert result.issues[0].message == "brief must be a JSON object"
    with pytest.raises(ValueError, match="JSON object"):
        parse_brief("nope")


@pytest.mark.parametrize("key", ["table", "tables", "headers", "thead", "tbody"])
def test_table_like_keys_are_rejected(key: str) -> None:
    """Table-shaped keys are rejected anywhere in the document."""
    document = _brief()
    document["c"][0][key] = []
    _assert_issue(document, f"table-like key '{key}'")


def test_app_metric_keys_and_chart_metrics_are_rejected() -> None:
    """A key or a chart metric that the app already shows is rejected."""
    keyed = _brief()
    keyed["c"][0]["Steps"] = 10
    _assert_issue(keyed, "key 'Steps' duplicates an Oura app field")
    metric = _brief()
    metric["registry"][0]["metric"] = "steps"
    _assert_issue(metric, "chart metric 'steps' duplicates an Oura app field")


def test_app_metrics_can_be_replaced() -> None:
    """A caller-supplied set replaces the default instead of extending it."""
    document = _brief()
    document["registry"][0]["metric"] = "steps"
    assert validate_document(document, app_metrics=["lagged_balance"]).ok
    document["registry"][0]["metric"] = "lagged_balance"
    _assert_issue(
        document,
        "chart metric 'lagged_balance'",
        app_metrics=["lagged_balance"],
    )


def test_chart_class_must_be_in_the_allowed_set() -> None:
    """An unknown chart class is rejected."""
    document = _brief()
    document["registry"][0]["cls"] = "sparkline"
    _assert_issue(document, "chart class 'sparkline' is not allowed")


def test_chart_n_must_be_an_integer_of_at_least_one() -> None:
    """Zero, a boolean, and a float are not an integer n."""
    for value in (0, True, 1.5):
        document = _brief()
        document["registry"][0]["n"] = value
        _assert_issue(document, "needs an integer n of at least 1")


def test_chart_n_below_14_requires_early() -> None:
    """n of 13 is an early signal. n of 14 does not require the flag."""
    early = _brief()
    early["registry"][0]["n"] = 13
    early["registry"][0]["early"] = False
    _assert_issue(early, "has n 13, which is below 14, so early must be true")
    allowed = _brief()
    allowed["registry"][0]["n"] = 13
    allowed["registry"][0]["early"] = True
    assert validate_document(allowed).ok
    boundary = _brief()
    boundary["registry"][0]["n"] = 14
    boundary["registry"][0]["early"] = False
    assert validate_document(boundary).ok


def test_block_n_below_14_requires_early() -> None:
    """A content block that carries n below 14 must set early."""
    rejected = _brief()
    rejected["c"][0]["n"] = 8
    rejected["c"][0]["early"] = False
    _assert_issue(rejected, "block 0 has n 8, which is below 14, so early must be true")
    allowed = _brief()
    allowed["c"][0]["n"] = 8
    allowed["c"][0]["early"] = True
    assert validate_document(allowed).ok
    unlabeled = _brief()
    unlabeled["c"].append({"label": "note"})
    assert validate_document(unlabeled).ok


@pytest.mark.parametrize("mode", ["push", "hold", "recover"])
def test_verdict_modes_are_accepted(mode: str) -> None:
    """push, hold, and recover all parse."""
    document = _brief()
    document["verdict"]["mode"] = mode
    assert validate_document(document).ok
    assert parse_brief(document).verdict.mode == mode


def test_verdict_mode_must_be_known() -> None:
    """Only push, hold, and recover are verdict modes."""
    document = _brief()
    document["verdict"]["mode"] = "fly"
    _assert_issue(document, "verdict mode 'fly' is not one of push, hold, recover")
    document["verdict"]["mode"] = 1
    _assert_issue(document, "verdict mode 'int' is not one of push, hold, recover")


def test_verdict_line_is_capped_at_140_characters() -> None:
    """140 characters pass and 141 fail."""
    allowed = _brief()
    allowed["verdict"]["line"] = "a" * 140
    assert validate_document(allowed).ok
    rejected = _brief()
    rejected["verdict"]["line"] = "b" * 141
    _assert_issue(rejected, "verdict line is 141 characters, and the maximum is 140")


def test_at_most_two_angles() -> None:
    """Two angles pass. A third angle fails."""
    allowed = _second_angle(_brief())
    assert validate_document(allowed).ok
    rejected = _second_angle(_brief())
    third = copy.deepcopy(rejected["angles"][0])
    third["fingerprint"] = "fp-3"
    rejected["angles"].append(third)
    candidate = copy.deepcopy(rejected["candidates"][0])
    candidate["fingerprint"] = "fp-3"
    rejected["candidates"].append(candidate)
    _assert_issue(rejected, "a brief has 3 angles, and the maximum is 2")


def test_a_quiet_brief_has_no_angles_and_one_chat_line() -> None:
    """Quiet turns angles off and keeps a single chat line."""
    document = _quiet(_brief())
    assert validate_document(document).ok
    with_angle = _quiet(_brief())
    with_angle["angles"] = _brief()["angles"]
    _assert_issue(with_angle, "a quiet brief cannot include angles")
    two_lines = _quiet(_brief())
    two_lines["chat"] = ["Quiet synthetic window.", "Second line."]
    _assert_issue(two_lines, "a quiet brief must have 1 chat line")
    short = _brief()
    short["chat"] = ["Window value 1.25 over n of 20."]
    _assert_issue(short, "chat must have 2 lines")


def test_angle_fingerprint_must_match_one_candidate() -> None:
    """An unknown fingerprint is rejected."""
    document = _brief()
    document["angles"][0]["fingerprint"] = "fp-missing"
    _assert_issue(document, "angle fingerprint 'fp-missing' is not a candidate")


def test_angle_fingerprint_cannot_repeat() -> None:
    """The same fingerprint on two angles is rejected."""
    document = _second_angle(_brief())
    document["angles"][1]["fingerprint"] = "fp-1"
    _assert_issue(document, "angle fingerprint 'fp-1' is repeated")


def test_candidate_fingerprint_cannot_repeat() -> None:
    """Two candidates that share a fingerprint are rejected."""
    document = _brief()
    document["candidates"].append(copy.deepcopy(document["candidates"][0]))
    _assert_issue(document, "candidate fingerprint 'fp-1' is repeated")


def test_novelty_zero_is_cooldown() -> None:
    """A candidate with novelty 0 cannot be used as an angle."""
    document = _brief()
    document["candidates"][0]["novelty"] = 0
    _assert_issue(document, "angle fingerprint 'fp-1' is in cooldown")


@pytest.mark.parametrize("field", ["title", "takeaway", "caveat"])
def test_angle_text_fields_are_mandatory(field: str) -> None:
    """Title, takeaway, and caveat must be non-empty."""
    document = _brief()
    document["angles"][0][field] = "  "
    _assert_issue(document, f"angle 0 is missing a {field}")


def test_numbers_must_be_grounded_within_tolerance() -> None:
    """A cited number must sit within 0.05 of brief data or candidate evidence."""
    missing = _brief()
    missing["angles"][0]["takeaway"] = "The value 9.5 coincided with the window."
    _assert_issue(
        missing,
        "number 9.5 in angle 0 takeaway is not in the brief data or the candidate evidence",
    )
    near = _brief()
    near["angles"][0]["takeaway"] = "The value 1.20 coincided with the window."
    assert validate_document(near).ok
    far = _brief()
    far["chat"][0] = "Window value 1.19 over n of 20."
    _assert_issue(far, "number 1.19 in chat line 0")


def test_small_integers_and_clock_times_need_no_evidence() -> None:
    """Integers 0 through 3, and clock times, are not claims about the series."""
    allowed = _brief()
    allowed["angles"][0]["title"] = "1 chart, checked at 07:30."
    assert validate_document(allowed).ok
    rejected = _brief()
    rejected["chat"][1] = "Checked at 07:30, then 9."
    _assert_issue(rejected, "number 9 in chat line 1")


@pytest.mark.parametrize("phrase", ["causes", "caused", "because of", "thanks to"])
def test_causal_language_is_rejected(phrase: str) -> None:
    """The neutral causal phrases are rejected, including mixed case."""
    document = _brief()
    document["verdict"]["line"] = f"The series {phrase.upper()} a shift."
    _assert_issue(document, f"causal language '{phrase}' is not allowed")


def test_a_dose_or_medication_change_is_rejected() -> None:
    """A generic change-of-dose sentence is rejected. Naming a dose is not."""
    rejected = _brief()
    rejected["chat"][1] = "Please increase the dose tomorrow."
    _assert_issue(rejected, "a dose or medication change is not allowed")
    medication = _brief()
    medication["chat"][1] = "Please change your medication."
    _assert_issue(medication, "a dose or medication change is not allowed")
    allowed = _brief()
    allowed["chat"][1] = "The recorded dose stayed empty."
    assert validate_document(allowed).ok


def test_long_dashes_are_rejected() -> None:
    """Both typographic dash characters are rejected."""
    for dash in ("\u2014", "\u2013"):
        document = _brief()
        document["verdict"]["line"] = f"A flat line {dash} synthetic."
        _assert_issue(document, "typographic long dash is not allowed")


def test_serialized_data_line_is_capped() -> None:
    """The canvas DATA line for a brief is limited to 32000 bytes."""
    document = _brief()
    document["c"][0]["pad"] = "a" * 40000
    _assert_issue(document, "serialized DATA line is")
    _assert_issue(document, "maximum is 32000")


def test_private_rules_add_patterns_and_a_missing_file_is_not_an_error(
    tmp_path: Path,
) -> None:
    """A missing rules file keeps the defaults. A present file adds rules."""
    missing = tmp_path / "absent.json"
    assert load_rules({RULES_FILE_ENV: str(missing)}).sensitive_labels == ()
    assert load_rules({}).causal_phrases == Rules().causal_phrases
    assert validate_document(_brief(), rules=load_rules({RULES_FILE_ENV: str(missing)})).ok

    path = tmp_path / "rules.json"
    path.write_text(
        json.dumps(
            {
                "sensitive_labels": ["sensitiveword1", "sensitiveword2"],
                "causal_phrases": ["led to"],
                "dose_patterns": [r"\bavoid the marker\b"],
            }
        ),
        encoding="utf-8",
    )
    loaded = load_rules({RULES_FILE_ENV: str(path)})
    assert loaded.sensitive_labels == ("sensitiveword1", "sensitiveword2")
    assert "causes" in loaded.causal_phrases
    assert "led to" in loaded.causal_phrases

    planted = _brief()
    planted["chat"][1] = "This mentions sensitiveword1."
    messages = _messages(planted, rules=loaded)
    assert "a sensitive label is not allowed" in messages
    assert all("sensitiveword1" not in message for message in messages)

    extra = _brief()
    extra["verdict"]["line"] = "The shift led to a flat line."
    _assert_issue(extra, "causal language 'led to'", rules=loaded)
    still = _brief()
    still["verdict"]["line"] = "This causes a flat line."
    _assert_issue(still, "causal language 'causes'", rules=loaded)
    marker = _brief()
    marker["chat"][1] = "Please avoid the marker today."
    _assert_issue(marker, "a dose or medication change is not allowed", rules=loaded)

    untouched = _brief()
    untouched["chat"][1] = "No private label is present."
    assert validate_document(untouched, rules=loaded).ok


def test_a_bad_private_rules_file_is_an_error(tmp_path: Path) -> None:
    """A present but unusable rules file fails. It is not treated as empty."""
    path = tmp_path / "rules.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(RulesError, match="not valid JSON"):
        load_rules({RULES_FILE_ENV: str(path)})
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(RulesError, match="JSON object"):
        load_rules({RULES_FILE_ENV: str(path)})
    path.write_text(json.dumps({"sensitive_labels": [""]}), encoding="utf-8")
    with pytest.raises(RulesError, match="empty string"):
        load_rules({RULES_FILE_ENV: str(path)})
    path.write_text(json.dumps({"nope": []}), encoding="utf-8")
    with pytest.raises(RulesError, match="unknown key"):
        load_rules({RULES_FILE_ENV: str(path)})
    path.write_text(json.dumps({"dose_patterns": ["("]}), encoding="utf-8")
    with pytest.raises(RulesError, match="regular expression"):
        load_rules({RULES_FILE_ENV: str(path)})
    path.write_text(json.dumps({"sensitive_labels": [1]}), encoding="utf-8")
    with pytest.raises(RulesError, match="list of strings"):
        load_rules({RULES_FILE_ENV: str(path)})
    path.write_text("{}", encoding="utf-8")
    path.chmod(0)
    try:
        with pytest.raises(RulesError, match="cannot read"):
            load_rules({RULES_FILE_ENV: str(path)})
    finally:
        path.chmod(0o644)


def test_a_broken_dose_pattern_on_a_rules_object_is_reported() -> None:
    """An invalid expression is a rule failure, not a crash."""
    _assert_issue(_brief(), "not a valid regular expression", rules=Rules(dose_patterns=("(",)))


def test_load_rules_reads_the_process_environment(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """An unset variable uses the defaults. A set variable reads that file."""
    monkeypatch.delenv(RULES_FILE_ENV, raising=False)
    assert load_rules().sensitive_labels == ()
    path = tmp_path / "rules.json"
    path.write_text(
        json.dumps({"sensitive_labels": ["sensitiveword2"]}),
        encoding="utf-8",
    )
    monkeypatch.setenv(RULES_FILE_ENV, str(path))
    loaded = load_rules()
    assert loaded.sensitive_labels == ("sensitiveword2",)
    planted = _brief()
    planted["chat"][1] = "Label sensitiveword2 is present."
    _assert_issue(planted, "a sensitive label is not allowed", rules=loaded)


def test_broken_shapes_are_named() -> None:
    """Each broken field reports that field, including nested and missing data."""
    missing = _brief()
    del missing["meta"]
    _assert_issue(missing, "brief is missing 'meta'")
    meta = _brief()
    meta["meta"] = []
    _assert_issue(meta, "meta must be an object")
    meta = _brief()
    meta["meta"]["zone"] = "utc"
    _assert_issue(meta, "unknown meta key 'zone'")
    meta = _brief()
    meta["meta"]["slot"] = " "
    _assert_issue(meta, "meta.slot must be a non-empty string")
    meta = _brief()
    meta["meta"]["quiet"] = "yes"
    _assert_issue(meta, "meta.quiet must be true or false")
    verdict = _brief()
    verdict["verdict"] = []
    _assert_issue(verdict, "verdict must be an object")
    verdict = _brief()
    verdict["verdict"]["note"] = "x"
    _assert_issue(verdict, "unknown verdict key 'note'")
    verdict = _brief()
    verdict["verdict"]["line"] = 5
    _assert_issue(verdict, "verdict line must be a string")
    chart = _brief()
    chart["registry"] = ["nope"]
    _assert_issue(chart, "chart 0 must be an object")
    chart = _brief()
    chart["registry"][0]["extra"] = 1
    _assert_issue(chart, "has unknown key 'extra'")
    chart = _brief()
    chart["registry"][0]["id"] = ""
    _assert_issue(chart, "chart 0 needs an id")
    chart = _brief()
    chart["registry"][0]["metric"] = ""
    _assert_issue(chart, "needs a metric")
    chart = _brief()
    chart["registry"][0]["cls"] = 1
    _assert_issue(chart, "chart class 'int' is not allowed")
    chart = _brief()
    chart["registry"][0]["n"] = 20
    chart["registry"][0]["early"] = "yes"
    _assert_issue(chart, "early must be true or false")
    blocks = _brief()
    blocks["c"] = "nope"
    _assert_issue(blocks, "c must be a list of blocks")
    blocks = _brief()
    blocks["c"] = ["nope"]
    _assert_issue(blocks, "block 0 must be an object")
    blocks = _brief()
    blocks["c"][0]["n"] = "8"
    _assert_issue(blocks, "block 0 needs an integer n of at least 1")
    blocks = _brief()
    blocks["c"][0]["early"] = "yes"
    _assert_issue(blocks, "block 0 early must be true or false")
    angles = _brief()
    angles["angles"] = "nope"
    _assert_issue(angles, "angles must be a list")
    angles = _brief()
    angles["angles"] = ["nope"]
    _assert_issue(angles, "angle 0 must be an object")
    angles = _brief()
    angles["angles"][0]["extra"] = 1
    _assert_issue(angles, "angle 0 has unknown key 'extra'")
    angles = _brief()
    angles["angles"][0]["fingerprint"] = ""
    _assert_issue(angles, "angle 0 needs a fingerprint")
    chat = _brief()
    chat["chat"] = [1, 2]
    _assert_issue(chat, "chat must be a list of strings")
    candidates = _brief()
    candidates["candidates"] = "nope"
    _assert_issue(candidates, "candidates must be a list")
    candidates = _brief()
    candidates["candidates"] = ["nope"]
    _assert_issue(candidates, "candidate 0 must be an object")
    candidates = _brief()
    candidates["candidates"][0]["extra"] = 1
    _assert_issue(candidates, "candidate 0 has unknown key 'extra'")
    candidates = _brief()
    candidates["candidates"][0]["fingerprint"] = ""
    _assert_issue(candidates, "candidate 0 needs a fingerprint")
    candidates = _brief()
    candidates["candidates"][0]["novelty"] = float("nan")
    _assert_issue(candidates, "novelty must be a finite number")
    candidates = _brief()
    candidates["candidates"][0]["novelty"] = True
    _assert_issue(candidates, "novelty must be a finite number")
    candidates = _brief()
    del candidates["candidates"][0]["evidence"]
    _assert_issue(candidates, "candidate 0 is missing evidence")
    candidates = _brief()
    candidates["candidates"][0]["summary"] = 1
    _assert_issue(candidates, "summary must be a string")
    odd = _brief()
    odd["c"][0]["value"] = float("inf")
    _assert_issue(odd, "brief cannot be serialized")
    odd = _brief()
    odd["c"][0][1] = "x"
    _assert_issue(odd, "brief keys must be strings")
    for key in ("verdict", "registry", "c", "angles", "chat", "candidates"):
        document = _brief()
        del document[key]
        _assert_issue(document, f"brief is missing '{key}'")
    angles = _brief()
    angles["angles"][0]["title"] = 1
    _assert_issue(angles, "angle 0 is missing a title")
    chat = _brief()
    chat["chat"] = "nope"
    _assert_issue(chat, "chat must be a list of strings")


def test_unreadable_inputs_and_shape_errors(tmp_path: Path) -> None:
    """Files that cannot be parsed, and a few broken shapes, fail clearly."""
    with pytest.raises(DocumentError, match="cannot read the brief"):
        validate_file(tmp_path / "missing.json", environ={})
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(DocumentError, match="brief is not valid JSON"):
        validate_file(broken, environ={})
    document = _brief()
    document["extra"] = 1
    _assert_issue(document, "unknown brief key 'extra'")
    document = _brief()
    document["registry"] = "nope"
    _assert_issue(document, "registry must be a list of charts")
    document = _brief()
    document["c"][0]["bad"] = {1, 2}
    _assert_issue(document, "brief cannot be serialized")


def test_canvas_accepts_one_data_line() -> None:
    """A canvas with one exact DATA line and no forbidden widgets passes."""
    assert lint_canvas(CANVAS).ok
    indented = "  const DATA = {} as unknown as Brief;\n"
    assert any("exactly one" in issue.message for issue in lint_canvas(indented).issues)


def test_canvas_rejects_forbidden_widgets() -> None:
    """Table, Properties, and Metrics imports or elements are rejected."""
    imported = 'import { Table } from "./ui";\nimport type { Metrics } from "./ui";\n' + CANVAS
    messages = [issue.message for issue in lint_canvas(imported).issues]
    assert "canvas imports Table" in messages
    assert "canvas imports Metrics" in messages
    elements = CANVAS + "const view = <Properties />;\nconst other = <Table></Table>;\n"
    element_messages = [issue.message for issue in lint_canvas(elements).issues]
    assert "canvas has a Properties element" in element_messages
    assert "canvas has a Table element" in element_messages


def test_canvas_rejects_a_long_dash_and_a_long_data_line() -> None:
    """A typographic dash and a DATA line over 32000 bytes are rejected."""
    dashed = CANVAS.replace("Stable", "Sta" + "\u2014" + "ble")
    assert any("long dash" in issue.message for issue in lint_canvas(dashed).issues)
    huge = "const DATA = " + json.dumps("a" * 40000) + " as unknown as Brief;\n"
    assert any("32000" in issue.message for issue in lint_canvas(huge).issues)
    doubled = CANVAS + CANVAS
    assert any("exactly one" in issue.message for issue in lint_canvas(doubled).issues)


def test_canvas_file_round_trip(tmp_path: Path) -> None:
    """The file helper reads source and reports a missing file."""
    path = tmp_path / "view.tsx"
    path.write_text(CANVAS, encoding="utf-8")
    assert lint_canvas_file(path).ok
    with pytest.raises(DocumentError, match="cannot read the canvas"):
        lint_canvas_file(tmp_path / "missing.tsx")


def _second_angle(document: dict[str, Any]) -> dict[str, Any]:
    angle = copy.deepcopy(document["angles"][0])
    angle["fingerprint"] = "fp-2"
    angle["title"] = "Another synthetic note"
    angle["takeaway"] = "The value 1.25 stayed level."
    angle["caveat"] = "n is 20 in this note too."
    document["angles"].append(angle)
    candidate = copy.deepcopy(document["candidates"][0])
    candidate["fingerprint"] = "fp-2"
    document["candidates"].append(candidate)
    return document


def _quiet(document: dict[str, Any]) -> dict[str, Any]:
    document["meta"]["quiet"] = True
    document["angles"] = []
    document["chat"] = ["Quiet synthetic window."]
    return document
