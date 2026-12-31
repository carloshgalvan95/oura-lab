"""Validate a brief and lint a canvas file.

The brief contract is a JSON object with ``meta``, ``verdict``, ``registry``,
``c``, ``angles``, ``chat``, and a separate ``candidates`` list. Charts,
angles, and chat lines have to follow the product rules. Numbers in an angle
or a chat line must be grounded in the brief data or in candidate evidence.

Neutral English patterns ship in this module. Sensitive labels and any extra
phrases are loaded from the JSON file named by ``OURA_LAB_RULES_FILE``. A
missing file is not an error: the sensitive-label list stays empty and the
neutral patterns stay in force.
"""

from __future__ import annotations

import json
import math
import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal, TypeGuard, cast

from oura_lab.endpoints import ENDPOINTS

RULES_FILE_ENV = "OURA_LAB_RULES_FILE"
DATA_PREFIX = "const DATA = "
DATA_SUFFIX = " as unknown as Brief;"
DATA_LINE_MAX_BYTES = 32000
VERDICT_LINE_MAX = 140
EARLY_BELOW = 14
NUMBER_TOLERANCE = 0.05

CHART_CLASSES = frozenset(
    {
        "trend",
        "derived",
        "balance",
        "forecast",
        "effect",
        "correlation",
        "dose_phase",
        "experiment",
    }
)
# Field names from endpoints.py that the Oura app already shows as daily figures.
DEFAULT_APP_METRICS = frozenset(
    {
        "score",
        "steps",
        "average_hrv",
        "average_heart_rate",
        "lowest_heart_rate",
        "efficiency",
        "total_sleep_duration",
        "temperature_deviation",
        "temperature_trend_deviation",
        "spo2_percentage",
        "active_calories",
        "total_calories",
        "vo2_max",
        "vascular_age",
        "stress_high",
        "recovery_high",
        "bpm",
    }
)
_TABLE_KEYS = frozenset({"table", "tables", "headers", "thead", "tbody"})
_TOP_KEYS = frozenset({"meta", "verdict", "registry", "c", "angles", "chat", "candidates"})
_MODES = frozenset({"push", "hold", "recover"})
_SMALL_INTEGERS = frozenset({"0", "1", "2", "3"})
_DOSE_PATTERN = (
    r"\b(?:increase|decrease|raise|lower|change|adjust|stop|start|skip|reduce)\b"
    r"(?:\s+\w+){0,4}\s+\b(?:dose|doses|medication|medications)\b"
)
_CLOCK = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
_NUMBER = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?!\w)")
_DATA_LINE = re.compile(r"^const DATA = .+ as unknown as Brief;\s*$")
_IMPORT_NAME = re.compile(r"\b(Table|Properties|Metrics)\b")
_JSX_NAME = re.compile(r"<\s*/?\s*(Table|Properties|Metrics)\b")
_LONG_DASHES = ("\u2014", "\u2013")

VerdictMode = Literal["push", "hold", "recover"]


class RulesError(ValueError):
    """Raised when the private rules file exists but cannot be used."""


class DocumentError(ValueError):
    """Raised when a brief or canvas file cannot be read."""


@dataclass(frozen=True, slots=True)
class Rules:
    """Patterns applied on top of the structural brief rules.

    ``causal_phrases`` are matched literally. ``dose_patterns`` are regular
    expressions. ``sensitive_labels`` are matched literally. All three are
    case-insensitive. The defaults are the neutral patterns; a private file
    appends to them.
    """

    sensitive_labels: tuple[str, ...] = ()
    causal_phrases: tuple[str, ...] = ("causes", "caused", "because of", "thanks to")
    dose_patterns: tuple[str, ...] = (_DOSE_PATTERN,)


@dataclass(frozen=True, slots=True)
class Meta:
    """Brief timing and whether the quiet layout is on."""

    slot: str
    quiet: bool


@dataclass(frozen=True, slots=True)
class Verdict:
    """The one-line verdict."""

    mode: VerdictMode
    line: str


@dataclass(frozen=True, slots=True)
class ChartEntry:
    """One registry row. ``cls`` is the chart class."""

    id: str
    cls: str
    metric: str
    n: int
    early: bool


@dataclass(frozen=True, slots=True)
class Angle:
    """One angle. The fingerprint points at a candidate."""

    fingerprint: str
    title: str
    takeaway: str
    caveat: str


@dataclass(frozen=True, slots=True)
class Candidate:
    """One candidate. ``evidence`` holds the numbers an angle may cite."""

    fingerprint: str
    novelty: float
    evidence: object
    summary: str


@dataclass(frozen=True, slots=True)
class Brief:
    """A brief that passed validation, plus its candidate list."""

    meta: Meta
    verdict: Verdict
    registry: tuple[ChartEntry, ...]
    blocks: tuple[Mapping[str, object], ...]
    angles: tuple[Angle, ...]
    chat: tuple[str, ...]
    candidates: tuple[Candidate, ...]


@dataclass(frozen=True, slots=True)
class Issue:
    """One rule failure. ``message`` is safe to print."""

    message: str


@dataclass(frozen=True, slots=True)
class ValidationResult:
    """The rule failures for one brief. Empty means the brief is valid."""

    issues: tuple[Issue, ...]

    @property
    def ok(self) -> bool:
        """Return True when the brief has no issues."""
        return not self.issues


@dataclass(frozen=True, slots=True)
class LintResult:
    """The lint failures for one canvas file."""

    issues: tuple[Issue, ...]

    @property
    def ok(self) -> bool:
        """Return True when the canvas has no issues."""
        return not self.issues


def endpoint_field_names() -> frozenset[str]:
    """Return every column name declared on an endpoint.

    Returns:
        Field names from the Oura API v2 registry in this package.
    """
    return frozenset(field.name for endpoint in ENDPOINTS for field in endpoint.fields)


def load_rules(environ: Mapping[str, str] | None = None) -> Rules:
    """Load neutral rules plus any private additions.

    Args:
        environ: Mapping to read instead of the process environment.

    Returns:
        The neutral rules when the variable is unset or the file is missing.
        Otherwise the neutral rules with the file's lists appended.

    Raises:
        RulesError: When the file exists but is not a usable rules object.
    """
    env = os.environ if environ is None else environ
    raw = env.get(RULES_FILE_ENV)
    if raw is None or raw.strip() == "":
        return Rules()
    path = Path(raw.strip())
    if not path.is_file():
        return Rules()
    return _merge_rules(_read_rules(path))


def validate_document(
    document: object,
    *,
    rules: Rules | None = None,
    app_metrics: CollectionNames | None = None,
) -> ValidationResult:
    """Validate one brief object.

    Args:
        document: A JSON value, usually the object loaded from a brief file.
        rules: Patterns to apply. Defaults to the neutral rules.
        app_metrics: Chart metrics and keys that duplicate the Oura app.
            Defaults to ``DEFAULT_APP_METRICS``. This replaces the default.

    Returns:
        Every rule failure. ``ok`` is True when there are none.
    """
    active = Rules() if rules is None else rules
    metrics = _metric_set(app_metrics)
    issues: list[Issue] = []
    if not isinstance(document, dict) or not _string_keyed(document):
        return ValidationResult((Issue("brief must be a JSON object"),))
    _check_keys(document, metrics, issues)
    _check_language(document, active, issues)
    _check_shape(document, metrics, issues)
    _check_data_line(document, issues)
    return ValidationResult(tuple(issues))


_NEW_BLOCK_KEYS = frozenset(
    {
        "title",
        "unit",
        "caption",
        "base_low",
        "base_high",
        "ewma",
        "regime",
        "hold_low",
        "hold_high",
        "modes",
        "stress_min",
        "recovery_min",
        "cumulative",
        "weekday_mean",
        "weekday_n",
        "anchor_day",
        "anchor_kg",
        "ci_level",
        "total",
        "ramp_order",
        "window_start",
        "window_end",
        "labels",
        "window_days",
    }
)
_ALIGNED_KEYS = frozenset({"ewma", "modes", "stress_min", "recovery_min", "cumulative", "total"})
# ADR 0019: the personal hub keeps factual Oura metrics out of the brief rules by living under
# `domains`, and every key of a domain is listed here. A key that is not listed is rejected, and the
# Oura app field names in DEFAULT_APP_METRICS stay rejected inside a domain as well.
HUB_DOMAIN_KEYS = {
    "sleep": frozenset(
        {
            "id",
            "n",
            "early",
            "days",
            "title",
            "caption",
            "total_sleep_min",
            "bedtime_start",
            "bedtime_end",
            "latency_min",
            "efficiency_pct",
            "deep_min",
            "rem_min",
            "light_min",
            "awake_min",
            "nap_count",
            "nap_min",
            "oura_window_start_min",
            "oura_window_end_min",
            "hypnogram",
            "hypnogram_step_min",
        }
    ),
    "night_vitals": frozenset(
        {
            "id",
            "n",
            "early",
            "days",
            "title",
            "caption",
            "average_hrv_ms",
            "lowest_hr_bpm",
            "lowest_hr_at",
            "average_breath",
            "temperature_deviation_c",
            "temperature_trend_deviation_c",
            "hrv_base_low",
            "hrv_base_high",
            "hr_base_low",
            "hr_base_high",
            "breath_base_low",
            "breath_base_high",
            "temp_base_low",
            "temp_base_high",
            "overnight_start",
            "overnight_step_s",
            "overnight_hr_bpm",
            "overnight_hrv_ms",
        }
    ),
    "activity": frozenset(
        {
            "id",
            "n",
            "early",
            "days",
            "title",
            "caption",
            "partial_day",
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
            "rest_mode_periods",
            "class_5_min",
            "class_step_min",
            "class_start_min",
        }
    ),
    "heart": frozenset(
        {
            "id",
            "n",
            "early",
            "days",
            "title",
            "caption",
            "hr_min_bpm",
            "hr_max_bpm",
            "hr_avg_awake_bpm",
            "workouts",
            "sessions",
            "hr_5_min",
            "hr_step_s",
        }
    ),
}
HUB_MAX_NIGHTS = 90
HUB_HYPNOGRAM_NIGHTS = 28
HUB_HYPNOGRAM_STEP_MIN = 5
HUB_HYPNOGRAM_MAX_STEPS = 288
_HUB_MINUTE_SERIES = (
    "total_sleep_min",
    "latency_min",
    "deep_min",
    "rem_min",
    "light_min",
    "awake_min",
    "nap_count",
    "nap_min",
)
_HUB_CLOCK_SERIES = ("bedtime_start", "bedtime_end")
_HUB_WINDOW_SERIES = ("oura_window_start_min", "oura_window_end_min")
HUB_OVERNIGHT_NIGHTS = 14
HUB_OVERNIGHT_STEP_S = 300
HUB_OVERNIGHT_MAX_STEPS = 288
# Each night vitals series with its allowed range. The personal band of a metric needs 14 values.
_HUB_VITAL_SERIES = (
    ("average_hrv_ms", "hrv", 0.0, 500.0),
    ("lowest_hr_bpm", "hr", 20.0, 250.0),
    ("average_breath", "breath", 0.0, 60.0),
    ("temperature_deviation_c", "temp", -10.0, 10.0),
)
_HUB_PHASE = re.compile(r"^[1-4]+$")
HUB_CLASS_DAYS = 14
HUB_CLASS_STEP_MIN = 5
HUB_CLASS_START_MIN = 240
HUB_CLASS_MAX_STEPS = 288
HUB_MAX_REST_PERIODS = 20
_HUB_CLASS = re.compile(r"^[0-5]+$")
# Each activity series with its inclusive range and whether it holds whole numbers.
_HUB_ACTIVITY_SERIES = (
    ("step_count", 0.0, 200000.0, True),
    ("active_kcal", 0.0, 20000.0, True),
    ("total_kcal", 0.0, 20000.0, True),
    ("walking_equivalent_m", 0.0, 300000.0, True),
    ("low_min", 0.0, 1440.0, False),
    ("medium_min", 0.0, 1440.0, False),
    ("high_min", 0.0, 1440.0, False),
    ("sedentary_min", 0.0, 1440.0, False),
    ("non_wear_min", 0.0, 1440.0, False),
)
_HUB_STRESS_SERIES = ("stress_min", "recovery_min")
_HUB_STRESS_SUMMARIES = frozenset({"restored", "normal", "stressful"})
_HUB_RESILIENCE_LEVELS = frozenset({"limited", "adequate", "solid", "strong", "exceptional"})
HUB_HEART_EVENT_DAYS = 28
HUB_HEART_CURVE_DAYS = 14
HUB_HEART_STEP_S = 300
HUB_HEART_MAX_STEPS = 288
HUB_HEART_MAX_EVENTS = 80
_HUB_HEART_SERIES = ("hr_min_bpm", "hr_max_bpm", "hr_avg_awake_bpm")
_HUB_WORKOUT_KEYS = frozenset(
    {"day", "activity", "duration_min", "intensity", "kcal", "start", "end"}
)
_HUB_SESSION_KEYS = frozenset({"day", "session_type", "duration_min", "start"})
_HUB_WORKOUT_INTENSITY = frozenset({"easy", "moderate", "hard"})
_HUB_MINUTES_PER_DAY = 1440
_ZONE_NAMES = frozenset({"push", "hold", "recover"})


def validate_snapshot(
    document: object,
    *,
    rules: Rules | None = None,
    app_metrics: CollectionNames | None = None,
) -> ValidationResult:
    """Validate one chart snapshot.

    Blocks that carry a new detail key must have ``n`` of at least 1, and
    ``early`` must be true when that ``n`` is below 14. Older fixtures that
    do not carry those keys are not held to that early rule.

    Args:
        document: A JSON snapshot.
        rules: Patterns to apply. Defaults to the private file when set,
            otherwise the neutral rules.
        app_metrics: Keys that duplicate the Oura app. Defaults to
            ``DEFAULT_APP_METRICS``.

    Returns:
        Every rule failure. ``ok`` is True when there are none.
    """
    active = load_rules() if rules is None else rules
    metrics = _metric_set(app_metrics)
    issues: list[Issue] = []
    if not isinstance(document, dict) or not _string_keyed(document):
        return ValidationResult((Issue("snapshot must be a JSON object"),))
    _walk_snapshot_keys(document, metrics, issues)
    _check_generated_at(document.get("generated_at"), issues)
    _check_ranges(document.get("ranges"), issues)
    _check_domains(document.get("domains"), active, issues)
    blocks = document.get("blocks")
    if isinstance(blocks, list):
        for index, block in enumerate(blocks):
            if not isinstance(block, dict) or not _string_keyed(block):
                issues.append(Issue(f"block {index} must be an object"))
                continue
            label = block.get("id")
            name = label if isinstance(label, str) and label.strip() else str(index)
            _check_snapshot_block(block, name, issues)
            _check_snapshot_words(block, name, active, issues)
    return ValidationResult(tuple(issues))


def parse_brief(
    document: object,
    *,
    rules: Rules | None = None,
    app_metrics: CollectionNames | None = None,
) -> Brief:
    """Validate ``document`` and return the typed brief.

    Args:
        document: A JSON object.
        rules: Patterns to apply. Defaults to the neutral rules.
        app_metrics: App metrics that replace the default set.

    Returns:
        The typed brief.

    Raises:
        ValueError: When validation fails. The message is the first issue.
    """
    result = validate_document(document, rules=rules, app_metrics=app_metrics)
    if not result.ok:
        raise ValueError(result.issues[0].message)
    return _build_brief(cast(Mapping[str, object], document))


def validate_file(
    path: Path,
    *,
    environ: Mapping[str, str] | None = None,
    app_metrics: CollectionNames | None = None,
) -> ValidationResult:
    """Validate the JSON file at ``path``.

    Args:
        path: Brief file to read.
        environ: Environment used to find the private rules file.
        app_metrics: App metrics that replace the default set.

    Returns:
        The validation result.

    Raises:
        DocumentError: When the file cannot be read or is not JSON.
        RulesError: When the private rules file exists but is unusable.
    """
    document = _read_json(path, "brief")
    return validate_document(document, rules=load_rules(environ), app_metrics=app_metrics)


def lint_canvas(text: str) -> LintResult:
    """Lint canvas source.

    The file must contain exactly one line ``const DATA = ... as unknown as
    Brief;``. That line is at most 32000 bytes. ``Table``, ``Properties``,
    and ``Metrics`` imports or elements are rejected, as are typographic long
    dashes.

    Args:
        text: Canvas source.

    Returns:
        The lint result.
    """
    issues: list[Issue] = []
    if any(dash in text for dash in _LONG_DASHES):
        issues.append(Issue("typographic long dash is not allowed"))
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("import ") or stripped.startswith("import type "):
            for match in _IMPORT_NAME.finditer(stripped):
                issues.append(Issue(f"canvas imports {match.group(1)}"))
    for match in _JSX_NAME.finditer(text):
        issues.append(Issue(f"canvas has a {match.group(1)} element"))
    data_lines = [line for line in text.splitlines() if _DATA_LINE.match(line)]
    if text.count(DATA_PREFIX) != 1 or len(data_lines) != 1:
        issues.append(
            Issue(
                "canvas must contain exactly one line shaped const DATA = ... as unknown as Brief;"
            )
        )
    elif len(data_lines[0].encode("utf-8")) > DATA_LINE_MAX_BYTES:
        size = len(data_lines[0].encode("utf-8"))
        issues.append(Issue(f"serialized DATA line is {size} bytes, and the maximum is 32000"))
    return LintResult(tuple(issues))


def lint_canvas_file(path: Path) -> LintResult:
    """Lint the canvas file at ``path``.

    Args:
        path: Source file to read.

    Returns:
        The lint result.

    Raises:
        DocumentError: When the file cannot be read.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        raise DocumentError("cannot read the canvas file") from None
    return lint_canvas(text)


def serialized_data_line(document: object) -> str:
    """Return the canvas DATA line for a JSON value.

    Args:
        document: A JSON-compatible value.

    Returns:
        One line ``const DATA = <json> as unknown as Brief;``.
    """
    body = json.dumps(
        document,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )
    return f"{DATA_PREFIX}{body}{DATA_SUFFIX}"


type CollectionNames = Sequence[str]


def _merge_rules(extra: Rules) -> Rules:
    base = Rules()
    return Rules(
        sensitive_labels=base.sensitive_labels + extra.sensitive_labels,
        causal_phrases=base.causal_phrases + extra.causal_phrases,
        dose_patterns=base.dose_patterns + extra.dose_patterns,
    )


def _read_rules(path: Path) -> Rules:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        raise RulesError("cannot read the private rules file") from None
    try:
        loaded = _json_loads(text)
    except json.JSONDecodeError:
        raise RulesError("private rules file is not valid JSON") from None
    mapping = _mapping(loaded)
    if mapping is None:
        raise RulesError("private rules file must be a JSON object")
    unknown = set(mapping) - {"sensitive_labels", "causal_phrases", "dose_patterns"}
    if unknown:
        name = sorted(unknown)[0]
        raise RulesError(f"private rules file has unknown key '{name}'")
    labels = _phrase_list(mapping.get("sensitive_labels"), "sensitive_labels")
    phrases = _phrase_list(mapping.get("causal_phrases"), "causal_phrases")
    patterns = _phrase_list(mapping.get("dose_patterns"), "dose_patterns")
    for pattern in patterns:
        try:
            re.compile(pattern, re.IGNORECASE)
        except re.error:
            raise RulesError("a private dose pattern is not a valid regular expression") from None
    return Rules(sensitive_labels=labels, causal_phrases=phrases, dose_patterns=patterns)


def _phrase_list(value: object, name: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise RulesError(f"private rules field '{name}' must be a list of strings")
    phrases = tuple(item for item in value if isinstance(item, str))
    if any(phrase.strip() == "" for phrase in phrases):
        raise RulesError(f"private rules field '{name}' contains an empty string")
    return phrases


def _metric_set(app_metrics: CollectionNames | None) -> frozenset[str]:
    source = DEFAULT_APP_METRICS if app_metrics is None else app_metrics
    return frozenset(name.casefold() for name in source)


def _check_keys(
    document: Mapping[str, object],
    metrics: frozenset[str],
    issues: list[Issue],
) -> None:
    _walk_keys(document, metrics, issues)


def _walk_keys(value: object, metrics: frozenset[str], issues: list[Issue]) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                issues.append(Issue("brief keys must be strings"))
            else:
                folded = key.casefold()
                if folded in _TABLE_KEYS:
                    issues.append(Issue(f"table-like key '{key}' is not allowed"))
                elif folded in metrics:
                    issues.append(Issue(f"key '{key}' duplicates an Oura app field"))
            _walk_keys(item, metrics, issues)
    elif isinstance(value, list):
        for item in value:
            _walk_keys(item, metrics, issues)


def _walk_snapshot_keys(value: object, metrics: frozenset[str], issues: list[Issue]) -> None:
    """Walk a snapshot. Keys inside a heatmap ``labels`` object are series ids."""
    if isinstance(value, list):
        for item in value:
            _walk_snapshot_keys(item, metrics, issues)
        return
    if not isinstance(value, dict):
        return
    labels = _heatmap_label_map(value)
    for key, item in value.items():
        if not isinstance(key, str):
            issues.append(Issue("brief keys must be strings"))
        else:
            folded = key.casefold()
            if folded in _TABLE_KEYS:
                issues.append(Issue(f"table-like key '{key}' is not allowed"))
            elif folded in metrics:
                issues.append(Issue(f"key '{key}' duplicates an Oura app field"))
        if labels is not None and key == "labels" and item is labels:
            _walk_heatmap_labels(item, metrics, issues)
        else:
            _walk_snapshot_keys(item, metrics, issues)


def _heatmap_label_map(value: dict[object, object]) -> dict[object, object] | None:
    if value.get("type") != "heatmap":
        return None
    labels = value.get("labels")
    if isinstance(labels, dict):
        return labels
    return None


def _walk_heatmap_labels(
    labels: dict[object, object],
    metrics: frozenset[str],
    issues: list[Issue],
) -> None:
    for key, item in labels.items():
        if not isinstance(key, str):
            issues.append(Issue("brief keys must be strings"))
        elif key.casefold() in _TABLE_KEYS:
            issues.append(Issue(f"table-like key '{key}' is not allowed"))
        _walk_snapshot_keys(item, metrics, issues)


def _check_language(document: object, rules: Rules, issues: list[Issue]) -> None:
    texts = _strings(document)
    combined = "\n".join(texts)
    if any(dash in combined for dash in _LONG_DASHES):
        issues.append(Issue("typographic long dash is not allowed"))
    for phrase in rules.causal_phrases:
        if _literal_hit(combined, phrase):
            issues.append(Issue(f"causal language '{phrase}' is not allowed"))
    compiled: list[re.Pattern[str]] = []
    for pattern in rules.dose_patterns:
        try:
            compiled.append(re.compile(pattern, re.IGNORECASE))
        except re.error:
            issues.append(Issue("a dose pattern is not a valid regular expression"))
            continue
    if any(pattern.search(combined) for pattern in compiled):
        issues.append(Issue("a dose or medication change is not allowed"))
    if any(_literal_hit(combined, label) for label in rules.sensitive_labels):
        issues.append(Issue("a sensitive label is not allowed"))


def _check_shape(
    document: Mapping[str, object],
    metrics: frozenset[str],
    issues: list[Issue],
) -> None:
    for key in sorted(set(document) - _TOP_KEYS):
        issues.append(Issue(f"unknown brief key '{key}'"))
    for key in ("meta", "verdict", "registry", "c", "angles", "chat", "candidates"):
        if key not in document:
            issues.append(Issue(f"brief is missing '{key}'"))
    meta = _check_meta(document.get("meta"), issues)
    _check_verdict(document.get("verdict"), issues)
    _check_registry(document.get("registry"), metrics, issues)
    _check_blocks(document.get("c"), issues)
    quiet = False if meta is None else meta[1]
    _check_angles(document.get("angles"), document.get("candidates"), quiet=quiet, issues=issues)
    _check_chat(document.get("chat"), quiet=quiet, issues=issues)
    _check_candidates(document.get("candidates"), issues)
    if meta is not None and "angles" in document and "chat" in document:
        _check_grounded_numbers(document, issues)


def _check_meta(value: object, issues: list[Issue]) -> tuple[str, bool] | None:
    mapping = _mapping(value)
    if mapping is None:
        if value is not None:
            issues.append(Issue("meta must be an object"))
        return None
    for key in sorted(set(mapping) - {"slot", "quiet"}):
        issues.append(Issue(f"unknown meta key '{key}'"))
    slot = mapping.get("slot")
    quiet = mapping.get("quiet")
    if not isinstance(slot, str) or slot.strip() == "":
        issues.append(Issue("meta.slot must be a non-empty string"))
        slot_ok = None
    else:
        slot_ok = slot
    if not isinstance(quiet, bool):
        issues.append(Issue("meta.quiet must be true or false"))
        return None
    if slot_ok is None:
        return None
    return slot_ok, quiet


def _check_verdict(value: object, issues: list[Issue]) -> None:
    mapping = _mapping(value)
    if mapping is None:
        if value is not None:
            issues.append(Issue("verdict must be an object"))
        return
    for key in sorted(set(mapping) - {"mode", "line"}):
        issues.append(Issue(f"unknown verdict key '{key}'"))
    mode = mapping.get("mode")
    line = mapping.get("line")
    if not isinstance(mode, str) or mode not in _MODES:
        shown = mode if isinstance(mode, str) else type(mode).__name__
        issues.append(Issue(f"verdict mode '{shown}' is not one of push, hold, recover"))
    if not isinstance(line, str):
        issues.append(Issue("verdict line must be a string"))
    elif len(line) > VERDICT_LINE_MAX:
        issues.append(Issue(f"verdict line is {len(line)} characters, and the maximum is 140"))


def _check_registry(value: object, metrics: frozenset[str], issues: list[Issue]) -> None:
    if not isinstance(value, list):
        if value is not None:
            issues.append(Issue("registry must be a list of charts"))
        return
    for index, item in enumerate(value):
        mapping = _mapping(item)
        if mapping is None:
            issues.append(Issue(f"chart {index} must be an object"))
            continue
        label = mapping.get("id")
        name = label if isinstance(label, str) and label.strip() else str(index)
        for key in sorted(set(mapping) - {"id", "cls", "metric", "n", "early"}):
            issues.append(Issue(f"chart '{name}' has unknown key '{key}'"))
        if not isinstance(label, str) or label.strip() == "":
            issues.append(Issue(f"chart {index} needs an id"))
        cls = mapping.get("cls")
        if not isinstance(cls, str) or cls not in CHART_CLASSES:
            shown = cls if isinstance(cls, str) else type(cls).__name__
            issues.append(Issue(f"chart class '{shown}' is not allowed"))
        metric = mapping.get("metric")
        if not isinstance(metric, str) or metric.strip() == "":
            issues.append(Issue(f"chart '{name}' needs a metric"))
        elif metric.casefold() in metrics:
            issues.append(Issue(f"chart metric '{metric}' duplicates an Oura app field"))
        n = _whole_number(mapping.get("n"))
        if n is None or n < 1:
            issues.append(Issue(f"chart '{name}' needs an integer n of at least 1"))
        elif n < EARLY_BELOW and mapping.get("early") is not True:
            issues.append(
                Issue(f"chart '{name}' has n {n}, which is below 14, so early must be true")
            )
        elif not isinstance(mapping.get("early"), bool):
            issues.append(Issue(f"chart '{name}' early must be true or false"))


def _check_blocks(value: object, issues: list[Issue]) -> None:
    if not isinstance(value, list):
        if value is not None:
            issues.append(Issue("c must be a list of blocks"))
        return
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            issues.append(Issue(f"block {index} must be an object"))
            continue
        _check_block_n(item, f"block {index}", issues)


def _check_block_n(mapping: Mapping[object, object], label: str, issues: list[Issue]) -> None:
    if "n" not in mapping:
        return
    n = _whole_number(mapping.get("n"))
    if n is None or n < 1:
        issues.append(Issue(f"{label} needs an integer n of at least 1"))
        return
    if n < EARLY_BELOW and mapping.get("early") is not True:
        issues.append(Issue(f"{label} has n {n}, which is below 14, so early must be true"))
    elif "early" in mapping and not isinstance(mapping.get("early"), bool):
        issues.append(Issue(f"{label} early must be true or false"))


def _check_angles(
    angles: object,
    candidates: object,
    *,
    quiet: bool,
    issues: list[Issue],
) -> None:
    if not isinstance(angles, list):
        if angles is not None:
            issues.append(Issue("angles must be a list"))
        return
    if len(angles) > 2:
        issues.append(Issue(f"a brief has {len(angles)} angles, and the maximum is 2"))
    if quiet and len(angles) > 0:
        issues.append(Issue("a quiet brief cannot include angles"))
    known, duplicates = _candidate_index(candidates)
    used: set[str] = set()
    for index, item in enumerate(angles):
        mapping = _mapping(item)
        if mapping is None:
            issues.append(Issue(f"angle {index} must be an object"))
            continue
        for key in sorted(set(mapping) - {"fingerprint", "title", "takeaway", "caveat"}):
            issues.append(Issue(f"angle {index} has unknown key '{key}'"))
        _required_text(mapping, index, "title", issues)
        _required_text(mapping, index, "takeaway", issues)
        _required_text(mapping, index, "caveat", issues)
        fingerprint = mapping.get("fingerprint")
        if not isinstance(fingerprint, str) or fingerprint.strip() == "":
            issues.append(Issue(f"angle {index} needs a fingerprint"))
            continue
        if fingerprint in used:
            issues.append(Issue(f"angle fingerprint '{fingerprint}' is repeated"))
        used.add(fingerprint)
        if fingerprint in duplicates:
            issues.append(Issue(f"candidate fingerprint '{fingerprint}' is repeated"))
        elif fingerprint not in known:
            issues.append(Issue(f"angle fingerprint '{fingerprint}' is not a candidate"))
        elif known[fingerprint] == 0:
            issues.append(Issue(f"angle fingerprint '{fingerprint}' is in cooldown"))


def _check_chat(value: object, *, quiet: bool, issues: list[Issue]) -> None:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        if value is not None:
            issues.append(Issue("chat must be a list of strings"))
        return
    expected = 1 if quiet else 2
    if len(value) != expected:
        if quiet:
            issues.append(Issue("a quiet brief must have 1 chat line"))
        else:
            issues.append(Issue("chat must have 2 lines"))


def _check_candidates(value: object, issues: list[Issue]) -> None:
    if not isinstance(value, list):
        if value is not None:
            issues.append(Issue("candidates must be a list"))
        return
    seen: set[str] = set()
    for index, item in enumerate(value):
        mapping = _mapping(item)
        if mapping is None:
            issues.append(Issue(f"candidate {index} must be an object"))
            continue
        for key in sorted(set(mapping) - {"fingerprint", "novelty", "evidence", "summary"}):
            issues.append(Issue(f"candidate {index} has unknown key '{key}'"))
        fingerprint = mapping.get("fingerprint")
        if not isinstance(fingerprint, str) or fingerprint.strip() == "":
            issues.append(Issue(f"candidate {index} needs a fingerprint"))
        elif fingerprint in seen:
            issues.append(Issue(f"candidate fingerprint '{fingerprint}' is repeated"))
        else:
            seen.add(fingerprint)
        if not _finite_number(mapping.get("novelty")):
            issues.append(Issue(f"candidate {index} novelty must be a finite number"))
        if "evidence" not in mapping:
            issues.append(Issue(f"candidate {index} is missing evidence"))
        summary = mapping.get("summary")
        if not isinstance(summary, str):
            issues.append(Issue(f"candidate {index} summary must be a string"))


def _candidate_index(value: object) -> tuple[dict[str, float], set[str]]:
    known: dict[str, float] = {}
    duplicates: set[str] = set()
    if not isinstance(value, list):
        return known, duplicates
    for item in value:
        mapping = _mapping(item)
        if mapping is None:
            continue
        fingerprint = mapping.get("fingerprint")
        novelty = mapping.get("novelty")
        if not isinstance(fingerprint, str) or not _finite_number(novelty):
            continue
        if fingerprint in known:
            duplicates.add(fingerprint)
        else:
            known[fingerprint] = float(novelty)
    return known, duplicates


def _check_grounded_numbers(document: Mapping[str, object], issues: list[Issue]) -> None:
    allowed = _allowed_numbers(document)
    angles = document.get("angles")
    if isinstance(angles, list):
        for index, item in enumerate(angles):
            mapping = _mapping(item)
            if mapping is None:
                continue
            for field in ("title", "takeaway", "caveat"):
                text = mapping.get(field)
                if isinstance(text, str):
                    _ungrounded(text, allowed, f"angle {index} {field}", issues)
    chat = document.get("chat")
    if isinstance(chat, list):
        for index, item in enumerate(chat):
            if isinstance(item, str):
                _ungrounded(item, allowed, f"chat line {index}", issues)


def _allowed_numbers(document: Mapping[str, object]) -> list[float]:
    found: list[float] = []
    _collect_numbers(document.get("registry"), found)
    _collect_numbers(document.get("c"), found)
    meta = cast(dict[str, object], document["meta"])
    for key, value in meta.items():
        if key != "slot":
            _collect_numbers(value, found)
    candidates = document.get("candidates")
    if isinstance(candidates, list):
        for item in candidates:
            mapping = _mapping(item)
            if mapping is not None and "evidence" in mapping:
                _collect_numbers(mapping.get("evidence"), found)
    return found


def _ungrounded(text: str, allowed: Sequence[float], where: str, issues: list[Issue]) -> None:
    for token, number in _numeric_tokens(text):
        if any(abs(number - item) <= NUMBER_TOLERANCE + 1e-9 for item in allowed):
            continue
        issues.append(
            Issue(f"number {token} in {where} is not in the brief data or the candidate evidence")
        )


def _numeric_tokens(text: str) -> list[tuple[str, float]]:
    masked = _CLOCK.sub(" ", text)
    tokens: list[tuple[str, float]] = []
    for match in _NUMBER.finditer(masked):
        token = match.group(0)
        if token in _SMALL_INTEGERS:
            continue
        tokens.append((token, float(token)))
    return tokens


def _collect_numbers(value: object, found: list[float]) -> None:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, int | float):
        if math.isfinite(float(value)):
            found.append(float(value))
        return
    if isinstance(value, str):
        found.extend(number for _, number in _numeric_tokens(value))
        return
    if isinstance(value, list):
        for item in value:
            _collect_numbers(item, found)
    elif isinstance(value, dict):
        for item in value.values():
            _collect_numbers(item, found)


def _check_data_line(document: object, issues: list[Issue]) -> None:
    try:
        encoded = serialized_data_line(document).encode("utf-8")
    except (TypeError, ValueError):
        issues.append(Issue("brief cannot be serialized"))
        return
    if len(encoded) > DATA_LINE_MAX_BYTES:
        issues.append(
            Issue(f"serialized DATA line is {len(encoded)} bytes, and the maximum is 32000")
        )


def _build_brief(document: Mapping[str, object]) -> Brief:
    meta_raw = cast(dict[str, object], document["meta"])
    verdict_raw = cast(dict[str, object], document["verdict"])
    mode = cast(str, verdict_raw["mode"])
    modes: dict[str, VerdictMode] = {"push": "push", "hold": "hold", "recover": "recover"}
    return Brief(
        meta=Meta(slot=cast(str, meta_raw["slot"]), quiet=cast(bool, meta_raw["quiet"])),
        verdict=Verdict(mode=modes[mode], line=cast(str, verdict_raw["line"])),
        registry=tuple(_build_chart(item) for item in cast(list[object], document["registry"])),
        blocks=tuple(
            cast(Mapping[str, object], item) for item in cast(list[object], document["c"])
        ),
        angles=tuple(_build_angle(item) for item in cast(list[object], document["angles"])),
        chat=tuple(cast(str, item) for item in cast(list[object], document["chat"])),
        candidates=tuple(
            _build_candidate(item) for item in cast(list[object], document["candidates"])
        ),
    )


def _build_chart(value: object) -> ChartEntry:
    mapping = cast(dict[str, object], value)
    return ChartEntry(
        id=cast(str, mapping["id"]),
        cls=cast(str, mapping["cls"]),
        metric=cast(str, mapping["metric"]),
        n=cast(int, mapping["n"]),
        early=cast(bool, mapping["early"]),
    )


def _build_angle(value: object) -> Angle:
    mapping = cast(dict[str, object], value)
    return Angle(
        fingerprint=cast(str, mapping["fingerprint"]),
        title=cast(str, mapping["title"]),
        takeaway=cast(str, mapping["takeaway"]),
        caveat=cast(str, mapping["caveat"]),
    )


def _build_candidate(value: object) -> Candidate:
    mapping = cast(dict[str, object], value)
    return Candidate(
        fingerprint=cast(str, mapping["fingerprint"]),
        novelty=float(cast(int | float, mapping["novelty"])),
        evidence=mapping.get("evidence"),
        summary=cast(str, mapping["summary"]),
    )


def _required_text(
    mapping: Mapping[str, object],
    index: int,
    field: str,
    issues: list[Issue],
) -> None:
    value = mapping.get(field)
    if not isinstance(value, str) or value.strip() == "":
        issues.append(Issue(f"angle {index} is missing a {field}"))


def _finite_number(value: object) -> TypeGuard[int | float]:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return False
    return math.isfinite(float(value))


def _check_generated_at(value: object, issues: list[Issue]) -> None:
    if value is None:
        return
    if not isinstance(value, str):
        issues.append(Issue("generated_at must be a string"))
        return
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        issues.append(Issue("generated_at must be ISO 8601 with an offset"))
        return
    if parsed.tzinfo is None or parsed.tzinfo.utcoffset(parsed) is None:
        issues.append(Issue("generated_at must be ISO 8601 with an offset"))


def _check_ranges(value: object, issues: list[Issue]) -> None:
    if value is None:
        return
    mapping = _mapping(value)
    if mapping is None:
        issues.append(Issue("ranges must be an object"))
        return
    for key, item in mapping.items():
        if not isinstance(item, list) or not item:
            issues.append(Issue(f"ranges for '{key}' must be an ascending list"))
            continue
        numbers: list[int] = []
        ok = True
        for entry in item:
            whole = _whole_number(entry)
            if whole is None or whole < 1:
                ok = False
                break
            numbers.append(whole)
        if not ok or numbers != sorted(set(numbers)):
            issues.append(Issue(f"ranges for '{key}' must be an ascending list"))


def _check_domains(value: object, rules: Rules, issues: list[Issue]) -> None:
    if value is None:
        return
    mapping = _mapping(value)
    if mapping is None:
        issues.append(Issue("domains must be an object"))
        return
    for name, item in mapping.items():
        if name not in HUB_DOMAIN_KEYS:
            issues.append(Issue(f"unknown hub domain '{name}'"))
            continue
        domain = _mapping(item)
        if domain is None:
            issues.append(Issue(f"domain '{name}' must be an object"))
            continue
        for key in sorted(set(domain) - HUB_DOMAIN_KEYS[name]):
            issues.append(Issue(f"domain '{name}' key '{key}' is not in the hub contract"))
        _check_snapshot_block(domain, name, issues)
        _check_snapshot_words(domain, name, rules, issues)
        if name == "sleep":
            _check_sleep_domain(domain, issues)
        elif name == "night_vitals":
            _check_night_vitals_domain(domain, issues)
        elif name == "activity":
            _check_activity_domain(domain, issues)
        elif name == "heart":
            _check_heart_domain(domain, issues)


def _check_sleep_domain(domain: Mapping[str, object], issues: list[Issue]) -> None:
    if domain.get("id") != "sleep":
        issues.append(Issue("domain 'sleep' must have the id 'sleep'"))
    days = _hub_days(domain.get("days"), issues)
    if days is None:
        return
    for key in _HUB_MINUTE_SERIES:
        _check_hub_numbers(domain, key, len(days), 0.0, float(_HUB_MINUTES_PER_DAY), issues)
    _check_hub_numbers(domain, "efficiency_pct", len(days), 0.0, 100.0, issues, optional=True)
    for key in _HUB_WINDOW_SERIES:
        _check_hub_numbers(
            domain,
            key,
            len(days),
            -float(_HUB_MINUTES_PER_DAY),
            float(_HUB_MINUTES_PER_DAY),
            issues,
            optional=True,
        )
    for key in _HUB_CLOCK_SERIES:
        _check_hub_clock(domain, key, len(days), issues)
    _check_hypnogram(domain, len(days), issues)


def _check_night_vitals_domain(domain: Mapping[str, object], issues: list[Issue]) -> None:
    name = "night_vitals"
    if domain.get("id") != name:
        issues.append(Issue("domain 'night_vitals' must have the id 'night_vitals'"))
    days = _hub_days(domain.get("days"), issues, name)
    if days is None:
        return
    count = len(days)
    for key, prefix, low, high in _HUB_VITAL_SERIES:
        _check_hub_numbers(domain, key, count, low, high, issues, name=name)
        _check_vital_band(domain, key, prefix, issues)
    _check_hub_numbers(
        domain,
        "temperature_trend_deviation_c",
        count,
        -10.0,
        10.0,
        issues,
        optional=True,
        name=name,
    )
    _check_hub_clock(domain, "lowest_hr_at", count, issues, optional=True, name=name)
    _check_overnight(domain, count, issues)


def _check_activity_domain(domain: Mapping[str, object], issues: list[Issue]) -> None:
    name = "activity"
    if domain.get("id") != name:
        issues.append(Issue("domain 'activity' must have the id 'activity'"))
    days = _hub_days(domain.get("days"), issues, name)
    if days is None:
        return
    count = len(days)
    parsed = [datetime.strptime(item, "%Y-%m-%d").date() for item in days]
    if any((later - earlier).days != 1 for earlier, later in zip(parsed, parsed[1:], strict=False)):
        issues.append(Issue("domain 'activity' days must run without a gap"))
    if "partial_day" in domain and domain["partial_day"] != days[-1]:
        issues.append(Issue("domain 'activity' partial_day must be the last day"))
    for key, low, high, whole in _HUB_ACTIVITY_SERIES:
        _check_hub_numbers(domain, key, count, low, high, issues, name=name)
        series = domain.get(key)
        if whole and isinstance(series, list):
            if any(item is not None and _whole_number(item) is None for item in series):
                issues.append(Issue(f"domain 'activity' {key} must hold whole numbers"))
    _check_activity_stress(domain, count, issues)
    _check_activity_labels(domain, "resilience_level", _HUB_RESILIENCE_LEVELS, count, issues)
    _check_rest_periods(domain, issues)
    _check_day_classes(domain, count, issues)


def _check_heart_domain(domain: Mapping[str, object], issues: list[Issue]) -> None:
    name = "heart"
    if domain.get("id") != name:
        issues.append(Issue("domain 'heart' must have the id 'heart'"))
    days = _hub_days(domain.get("days"), issues, name)
    if days is None:
        return
    count = len(days)
    parsed = [datetime.strptime(item, "%Y-%m-%d").date() for item in days]
    if any((later - earlier).days != 1 for earlier, later in zip(parsed, parsed[1:], strict=False)):
        issues.append(Issue("domain 'heart' days must run without a gap"))
    for key in _HUB_HEART_SERIES:
        _check_hub_numbers(domain, key, count, 20.0, 250.0, issues, name=name)
        series = domain.get(key)
        if isinstance(series, list) and any(
            item is not None and _whole_number(item) is None for item in series
        ):
            issues.append(Issue(f"domain 'heart' {key} must hold whole numbers"))
    _check_heart_events(domain, "workouts", _HUB_WORKOUT_KEYS, days, issues)
    _check_heart_events(domain, "sessions", _HUB_SESSION_KEYS, days, issues)
    _check_heart_curve(domain, count, issues)


def _check_heart_events(
    domain: Mapping[str, object],
    key: str,
    allowed: frozenset[str],
    days: Sequence[str],
    issues: list[Issue],
) -> None:
    if key not in domain:
        return
    events = domain[key]
    if not isinstance(events, list) or not 0 < len(events) <= HUB_HEART_MAX_EVENTS:
        issues.append(Issue(f"domain 'heart' {key} must hold 1 to {HUB_HEART_MAX_EVENTS} events"))
        return
    first = datetime.strptime(days[-1], "%Y-%m-%d").date()
    window_start = first - timedelta(days=HUB_HEART_EVENT_DAYS - 1)
    known = set(days)
    for event in events:
        mapping = _mapping(event)
        if mapping is None or set(mapping) != allowed:
            issues.append(Issue(f"domain 'heart' {key} objects have a closed key list"))
            return
        day_text = mapping.get("day")
        if not isinstance(day_text, str) or day_text not in known:
            issues.append(Issue(f"domain 'heart' {key} day must be one of days"))
            return
        day = datetime.strptime(day_text, "%Y-%m-%d").date()
        if day < window_start:
            issues.append(Issue(f"domain 'heart' {key} is limited to the latest 28 days"))
            return
        duration = mapping.get("duration_min")
        if not _finite_number(duration) or not 0.0 <= float(duration) <= 1440.0:
            issues.append(Issue(f"domain 'heart' {key} duration_min is outside 0 to 1440"))
            return
        if key == "workouts":
            intensity = mapping.get("intensity")
            if intensity is not None and intensity not in _HUB_WORKOUT_INTENSITY:
                issues.append(Issue("domain 'heart' workouts intensity is outside the contract"))
                return
            kcal = mapping.get("kcal")
            if kcal is not None and (not _finite_number(kcal) or not 0.0 <= float(kcal) <= 20000.0):
                issues.append(Issue("domain 'heart' workouts kcal is outside 0 to 20000"))
                return
            if not isinstance(mapping.get("activity"), str) or not mapping.get("activity"):
                issues.append(Issue("domain 'heart' workouts activity must be a non-empty string"))
                return
            for stamp_key in ("start", "end"):
                stamp = mapping.get(stamp_key)
                try:
                    if not isinstance(stamp, str):
                        raise ValueError
                    parsed_stamp = datetime.fromisoformat(stamp)
                except ValueError:
                    issues.append(
                        Issue(
                            "domain 'heart' workouts start and end must be ISO 8601 with an offset"
                        )
                    )
                    return
                offset = parsed_stamp.tzinfo
                if offset is None or offset.utcoffset(parsed_stamp) is None:
                    issues.append(
                        Issue(
                            "domain 'heart' workouts start and end must be ISO 8601 with an offset"
                        )
                    )
                    return
        else:
            session_type = mapping.get("session_type")
            if not isinstance(session_type, str) or not session_type:
                issues.append(
                    Issue("domain 'heart' sessions session_type must be a non-empty string")
                )
                return
            start = mapping.get("start")
            try:
                if not isinstance(start, str):
                    raise ValueError
                parsed = datetime.fromisoformat(start)
            except ValueError:
                issues.append(
                    Issue("domain 'heart' sessions start must be ISO 8601 with an offset")
                )
                return
            if parsed.tzinfo is None or parsed.tzinfo.utcoffset(parsed) is None:
                issues.append(
                    Issue("domain 'heart' sessions start must be ISO 8601 with an offset")
                )
                return


def _check_heart_curve(domain: Mapping[str, object], count: int, issues: list[Issue]) -> None:
    if "hr_5_min" not in domain and "hr_step_s" not in domain:
        return
    if domain.get("hr_step_s") != HUB_HEART_STEP_S:
        issues.append(Issue("domain 'heart' hr_step_s must be 300"))
    series = domain.get("hr_5_min")
    if not isinstance(series, list) or len(series) != count:
        issues.append(Issue("domain 'heart' hr_5_min must align with days"))
        return
    oldest = count - HUB_HEART_CURVE_DAYS
    for position, item in enumerate(series):
        if item is None:
            continue
        if position < oldest:
            issues.append(Issue("domain 'heart' hr_5_min is limited to the latest 14 days"))
            return
        if not _overnight_samples_ok(item, 20.0, 250.0):
            issues.append(Issue("domain 'heart' hr_5_min has an invalid sample list"))
            return


def _check_activity_stress(domain: Mapping[str, object], count: int, issues: list[Issue]) -> None:
    present = [key for key in _HUB_STRESS_SERIES if key in domain]
    if present and len(present) != len(_HUB_STRESS_SERIES):
        issues.append(Issue("domain 'activity' needs stress_min and recovery_min together"))
    if "stress_summary" in domain and "stress_min" not in domain:
        issues.append(Issue("domain 'activity' stress_summary needs stress_min"))
    for key in present:
        _check_hub_numbers(domain, key, count, 0.0, 1440.0, issues, name="activity")
    _check_activity_labels(domain, "stress_summary", _HUB_STRESS_SUMMARIES, count, issues)


def _check_activity_labels(
    domain: Mapping[str, object],
    key: str,
    allowed: frozenset[str],
    count: int,
    issues: list[Issue],
) -> None:
    if key not in domain:
        return
    series = domain[key]
    if not isinstance(series, list) or len(series) != count:
        issues.append(Issue(f"domain 'activity' {key} must align with days"))
        return
    if any(item is not None and item not in allowed for item in series):
        issues.append(Issue(f"domain 'activity' {key} has a label outside the contract"))


def _check_rest_periods(domain: Mapping[str, object], issues: list[Issue]) -> None:
    if "rest_mode_periods" not in domain:
        return
    periods = domain["rest_mode_periods"]
    if not isinstance(periods, list) or not 0 < len(periods) <= HUB_MAX_REST_PERIODS:
        issues.append(Issue("domain 'activity' rest_mode_periods must hold 1 to 20 periods"))
        return
    for period in periods:
        mapping = _mapping(period)
        if mapping is None or set(mapping) != {"start", "end"}:
            issues.append(Issue("domain 'activity' rest_mode_periods hold start and end only"))
            return
        try:
            start = datetime.strptime(str(mapping["start"]), "%Y-%m-%d").date()
            end_text = mapping["end"]
            end = None if end_text is None else datetime.strptime(str(end_text), "%Y-%m-%d").date()
        except ValueError:
            issues.append(Issue("domain 'activity' rest_mode_periods must use ISO dates"))
            return
        if end is not None and end < start:
            issues.append(Issue("domain 'activity' rest_mode_periods end before they start"))
            return


def _check_day_classes(domain: Mapping[str, object], count: int, issues: list[Issue]) -> None:
    keys = ("class_5_min", "class_step_min", "class_start_min")
    if not any(key in domain for key in keys):
        return
    if domain.get("class_step_min") != HUB_CLASS_STEP_MIN:
        issues.append(Issue("domain 'activity' class_step_min must be 5"))
    if domain.get("class_start_min") != HUB_CLASS_START_MIN:
        issues.append(Issue("domain 'activity' class_start_min must be 240"))
    series = domain.get("class_5_min")
    if not isinstance(series, list) or len(series) != count:
        issues.append(Issue("domain 'activity' class_5_min must align with days"))
        return
    oldest = count - HUB_CLASS_DAYS
    for position, item in enumerate(series):
        if item is None:
            continue
        if position < oldest:
            issues.append(Issue("domain 'activity' class_5_min is limited to the latest 14 days"))
            return
        if (
            not isinstance(item, str)
            or len(item) > HUB_CLASS_MAX_STEPS
            or _HUB_CLASS.fullmatch(item) is None
        ):
            issues.append(Issue("domain 'activity' class_5_min codes must be 0 to 5"))
            return


def _check_vital_band(
    domain: Mapping[str, object], key: str, prefix: str, issues: list[Issue]
) -> None:
    low_key = f"{prefix}_base_low"
    high_key = f"{prefix}_base_high"
    low = domain.get(low_key)
    high = domain.get(high_key)
    if low is None and high is None:
        return
    if not _finite_number(low) or not _finite_number(high) or float(low) >= float(high):
        issues.append(Issue(f"domain 'night_vitals' needs {low_key} below {high_key}"))
    if _present_count(domain.get(key)) < EARLY_BELOW:
        issues.append(Issue(f"domain 'night_vitals' {prefix} band needs 14 present values"))


def _check_overnight(domain: Mapping[str, object], count: int, issues: list[Issue]) -> None:
    series = [key for key in ("overnight_hr_bpm", "overnight_hrv_ms") if key in domain]
    if not series and "overnight_start" not in domain and "overnight_step_s" not in domain:
        return
    if domain.get("overnight_step_s") != HUB_OVERNIGHT_STEP_S:
        issues.append(Issue("domain 'night_vitals' overnight_step_s must be 300"))
    _check_hub_clock(domain, "overnight_start", count, issues, name="night_vitals")
    starts = domain.get("overnight_start")
    oldest = count - HUB_OVERNIGHT_NIGHTS
    for key in series:
        values = domain[key]
        low, high = (20.0, 250.0) if key == "overnight_hr_bpm" else (0.0, 500.0)
        if not isinstance(values, list) or len(values) != count:
            issues.append(Issue(f"domain 'night_vitals' {key} must align with days"))
            continue
        for position, item in enumerate(values):
            if item is None:
                continue
            if position < oldest:
                issues.append(
                    Issue(f"domain 'night_vitals' {key} is limited to the latest 14 nights")
                )
                break
            if not _overnight_samples_ok(item, low, high):
                issues.append(Issue(f"domain 'night_vitals' {key} has an invalid sample list"))
                break
            if not isinstance(starts, list) or starts[position] is None:
                issues.append(Issue(f"domain 'night_vitals' {key} needs overnight_start"))
                break


def _overnight_samples_ok(item: object, low: float, high: float) -> bool:
    if not isinstance(item, list) or not 0 < len(item) <= HUB_OVERNIGHT_MAX_STEPS:
        return False
    return all(
        sample is None or (_whole_number(sample) is not None and low <= float(sample) <= high)
        for sample in item
    )


def _hub_days(value: object, issues: list[Issue], name: str = "sleep") -> list[str] | None:
    if not isinstance(value, list) or not value:
        issues.append(Issue(f"domain '{name}' needs a non-empty days list"))
        return None
    if len(value) > HUB_MAX_NIGHTS:
        issues.append(Issue(f"domain '{name}' carries more than {HUB_MAX_NIGHTS} nights"))
    parsed: list[str] = []
    for item in value:
        try:
            if not isinstance(item, str):
                raise ValueError
            datetime.strptime(item, "%Y-%m-%d")
        except ValueError:
            issues.append(Issue(f"domain '{name}' days must be ISO dates"))
            return None
        parsed.append(item)
    if parsed != sorted(set(parsed)):
        issues.append(Issue(f"domain '{name}' days must be ascending and unique"))
    return parsed


def _check_hub_numbers(
    domain: Mapping[str, object],
    key: str,
    count: int,
    low: float,
    high: float,
    issues: list[Issue],
    *,
    optional: bool = False,
    name: str = "sleep",
) -> None:
    if key not in domain:
        if not optional:
            issues.append(Issue(f"domain '{name}' is missing {key}"))
        return
    series = domain[key]
    if not isinstance(series, list) or len(series) != count:
        issues.append(Issue(f"domain '{name}' {key} must align with days"))
        return
    for item in series:
        if item is None:
            continue
        if not _finite_number(item) or not low <= float(item) <= high:
            issues.append(Issue(f"domain '{name}' {key} has a value outside {low:g} to {high:g}"))
            return


def _check_hub_clock(
    domain: Mapping[str, object],
    key: str,
    count: int,
    issues: list[Issue],
    *,
    optional: bool = False,
    name: str = "sleep",
) -> None:
    if key not in domain:
        if not optional:
            issues.append(Issue(f"domain '{name}' is missing {key}"))
        return
    series = domain[key]
    if not isinstance(series, list) or len(series) != count:
        issues.append(Issue(f"domain '{name}' {key} must align with days"))
        return
    for item in series:
        if item is None:
            continue
        try:
            if not isinstance(item, str):
                raise ValueError
            parsed = datetime.fromisoformat(item)
        except ValueError:
            issues.append(Issue(f"domain '{name}' {key} must be ISO 8601 with an offset"))
            return
        if parsed.tzinfo is None or parsed.tzinfo.utcoffset(parsed) is None:
            issues.append(Issue(f"domain '{name}' {key} must be ISO 8601 with an offset"))
            return


def _check_hypnogram(domain: Mapping[str, object], count: int, issues: list[Issue]) -> None:
    if "hypnogram" not in domain:
        return
    if domain.get("hypnogram_step_min") != HUB_HYPNOGRAM_STEP_MIN:
        issues.append(Issue("domain 'sleep' hypnogram_step_min must be 5"))
    series = domain["hypnogram"]
    if not isinstance(series, list) or len(series) != count:
        issues.append(Issue("domain 'sleep' hypnogram must align with days"))
        return
    oldest = count - HUB_HYPNOGRAM_NIGHTS
    for position, item in enumerate(series):
        if item is None:
            continue
        if position < oldest:
            issues.append(Issue("domain 'sleep' hypnogram is limited to the latest 28 nights"))
            return
        if (
            not isinstance(item, str)
            or len(item) > HUB_HYPNOGRAM_MAX_STEPS
            or _HUB_PHASE.fullmatch(item) is None
        ):
            issues.append(Issue("domain 'sleep' hypnogram codes must be 1 to 4"))
            return


def _check_snapshot_block(block: Mapping[str, object], name: str, issues: list[Issue]) -> None:
    if not _NEW_BLOCK_KEYS.intersection(block):
        return
    count = _whole_number(block.get("n"))
    if count is None or count < 1:
        issues.append(Issue(f"block '{name}' needs an integer n of at least 1"))
    elif count < EARLY_BELOW and block.get("early") is not True:
        issues.append(
            Issue(f"block '{name}' has n {count}, which is below 14, so early must be true")
        )
    days = block.get("days")
    day_count = len(days) if isinstance(days, list) else None
    for key in sorted(_ALIGNED_KEYS.intersection(block)):
        series = block[key]
        if day_count is None or not isinstance(series, list) or len(series) != day_count:
            issues.append(Issue(f"block '{name}' {key} must align with days"))
    for key in ("weekday_mean", "weekday_n"):
        if key not in block:
            continue
        series = block[key]
        if not isinstance(series, list) or len(series) != 7:
            issues.append(Issue(f"block '{name}' {key} must have 7 entries"))
    _check_base_band(block, name, issues)
    _check_modes(block, name, issues)
    _check_ramp_order(block, name, issues)
    _check_ci_level(block, name, issues)


def _check_base_band(block: Mapping[str, object], name: str, issues: list[Issue]) -> None:
    has_low = "base_low" in block
    has_high = "base_high" in block
    if has_low != has_high:
        issues.append(Issue(f"block '{name}' needs both base_low and base_high"))
        return
    if not has_low:
        return
    low = block.get("base_low")
    high = block.get("base_high")
    if not _finite_number(low) or not _finite_number(high) or float(low) >= float(high):
        issues.append(Issue(f"block '{name}' needs base_low below base_high"))
    present = _present_count(block.get("index"))
    if present < EARLY_BELOW:
        issues.append(Issue(f"block '{name}' base band needs 14 present values"))


def _check_modes(block: Mapping[str, object], name: str, issues: list[Issue]) -> None:
    if "modes" not in block:
        return
    modes = block["modes"]
    if not isinstance(modes, list):
        issues.append(Issue(f"block '{name}' modes must be a list"))
        return
    for mode in modes:
        if mode is not None and mode not in _ZONE_NAMES:
            issues.append(Issue(f"block '{name}' has a mode outside push, hold, recover"))
            return


def _check_ramp_order(block: Mapping[str, object], name: str, issues: list[Issue]) -> None:
    if "ramp_order" not in block:
        return
    order = block["ramp_order"]
    series = block.get("series")
    if not isinstance(order, list) or not isinstance(series, list):
        issues.append(Issue(f"block '{name}' ramp_order must permute the series names"))
        return
    names: list[str] = []
    for item in series:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            names.append(item["name"])
    if sorted(str(item) for item in order) != sorted(names) or len(order) != len(names):
        issues.append(Issue(f"block '{name}' ramp_order must permute the series names"))


def _check_ci_level(block: Mapping[str, object], name: str, issues: list[Issue]) -> None:
    if "ci_level" not in block:
        return
    level = block["ci_level"]
    if not _finite_number(level) or not 0.0 < float(level) < 1.0:
        issues.append(Issue(f"block '{name}' ci_level must be between 0 and 1"))


def _present_count(value: object) -> int:
    if not isinstance(value, list):
        return 0
    return sum(1 for item in value if item is not None)


def _check_snapshot_words(
    block: Mapping[str, object],
    name: str,
    rules: Rules,
    issues: list[Issue],
) -> None:
    texts = _snapshot_texts(block)
    if texts:
        _check_language(texts, rules, issues)
    caption = block.get("caption")
    if isinstance(caption, str):
        _check_caption_numbers(caption, block, name, issues)


def _snapshot_texts(block: Mapping[str, object]) -> list[str]:
    texts: list[str] = []
    for key in ("title", "unit", "caption"):
        value = block.get(key)
        if isinstance(value, str):
            texts.append(value)
    labels = block.get("labels")
    if isinstance(labels, dict):
        for value in labels.values():
            if isinstance(value, str):
                texts.append(value)
    for key in ("tests", "series"):
        rows = block.get(key)
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            for field in ("exposure_label", "outcome_label", "label", "unit"):
                value = row.get(field)
                if isinstance(value, str):
                    texts.append(value)
    return texts


def _check_caption_numbers(
    caption: str,
    block: Mapping[str, object],
    name: str,
    issues: list[Issue],
) -> None:
    found: list[float] = []
    _snapshot_numbers(block, found)
    for match in _NUMBER.findall(caption):
        number = float(match)
        if not any(abs(number - item) <= NUMBER_TOLERANCE for item in found):
            issues.append(Issue(f"block '{name}' caption number {number} is not in the block"))


def _snapshot_numbers(value: object, found: list[float]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, int | float) and math.isfinite(float(value)):
        found.append(float(value))
        return
    if isinstance(value, list):
        for item in value:
            _snapshot_numbers(item, found)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "caption":
                continue
            _snapshot_numbers(item, found)


def _whole_number(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _strings(value: object) -> list[str]:
    found: list[str] = []
    if isinstance(value, str):
        found.append(value)
    elif isinstance(value, dict):
        for item in value.values():
            found.extend(_strings(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_strings(item))
    return found


def _literal_hit(text: str, phrase: str) -> bool:
    return re.search(rf"\b{re.escape(phrase)}\b", text, re.IGNORECASE) is not None


def _mapping(value: object) -> dict[str, object] | None:
    if not isinstance(value, dict) or not _string_keyed(value):
        return None
    return {key: item for key, item in value.items() if isinstance(key, str)}


def _string_keyed(value: dict[object, object]) -> bool:
    return all(isinstance(key, str) for key in value)


def _read_json(path: Path, label: str) -> object:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        raise DocumentError(f"cannot read the {label} file") from None
    try:
        return _json_loads(text)
    except json.JSONDecodeError:
        raise DocumentError(f"{label} is not valid JSON") from None


def _json_loads(text: str) -> object:
    loaded: object = json.loads(text)
    return loaded
