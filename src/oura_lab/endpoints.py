"""Oura API v2 collection registry.

Schemas and paths are taken from the Oura API v2 OpenAPI document
openapi-1.43.json (OpenAPI 3.1.0, info.version 2.0), fetched from
https://cloud.ouraring.com/v2/static/json/openapi-1.43.json.

Column names are property names from that document. Nested objects and arrays
are stored as JSON text under the property name. ``personal_info`` is opt-in
because that document contains personal identifiers. When it is stored, only
``id`` and ``weight`` are kept (ADR 0022).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

OPENAPI_DOCUMENT = "openapi-1.43.json"
OPENAPI_DOCUMENT_VERSION = "1.43"

FieldType = Literal["text", "int", "float", "bool", "date", "json"]
EndpointKind = Literal["date", "datetime", "none"]


@dataclass(frozen=True)
class Field:
    """One column taken from an OpenAPI property."""

    name: str
    type_name: FieldType


@dataclass(frozen=True)
class Endpoint:
    """One collection and the table that stores it."""

    name: str
    path: str
    kind: EndpointKind
    fields: tuple[Field, ...]
    alias_path: str | None = None
    opt_in: bool = False

    def date_column(self) -> str | None:
        """Return the day column used to find the earliest stored day.

        Returns:
            ``day`` or ``start_day`` when the document has one, otherwise None.
        """
        names = {item.name for item in self.fields}
        if "day" in names:
            return "day"
        if "start_day" in names:
            return "start_day"
        return None


def _fields(*items: tuple[str, FieldType]) -> tuple[Field, ...]:
    return tuple(Field(name, type_name) for name, type_name in items)


ENDPOINTS: tuple[Endpoint, ...] = (
    Endpoint(
        name="daily_sleep",
        path="/v2/usercollection/daily_sleep",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("contributors", "json"),
            ("day", "date"),
            ("score", "int"),
            ("timestamp", "text"),
        ),
    ),
    Endpoint(
        name="sleep",
        path="/v2/usercollection/sleep",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("average_breath", "float"),
            ("average_heart_rate", "float"),
            ("average_hrv", "int"),
            ("awake_time", "int"),
            ("bedtime_end", "text"),
            ("bedtime_start", "text"),
            ("day", "date"),
            ("deep_sleep_duration", "int"),
            ("efficiency", "int"),
            ("heart_rate", "json"),
            ("hrv", "json"),
            ("latency", "int"),
            ("light_sleep_duration", "int"),
            ("low_battery_alert", "bool"),
            ("lowest_heart_rate", "int"),
            ("movement_30_sec", "text"),
            ("period", "int"),
            ("readiness", "json"),
            ("readiness_score_delta", "int"),
            ("rem_sleep_duration", "int"),
            ("restless_periods", "int"),
            ("sleep_algorithm_version", "text"),
            ("sleep_analysis_reason", "text"),
            ("sleep_phase_30_sec", "text"),
            ("sleep_phase_5_min", "text"),
            ("sleep_score_delta", "int"),
            ("time_in_bed", "int"),
            ("total_sleep_duration", "int"),
            ("type", "text"),
            ("ring_id", "text"),
            ("app_sleep_phase_5_min", "text"),
        ),
    ),
    Endpoint(
        name="daily_readiness",
        path="/v2/usercollection/daily_readiness",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("contributors", "json"),
            ("day", "date"),
            ("score", "int"),
            ("temperature_deviation", "float"),
            ("temperature_trend_deviation", "float"),
            ("timestamp", "text"),
        ),
    ),
    Endpoint(
        name="daily_activity",
        path="/v2/usercollection/daily_activity",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("active_calories", "int"),
            ("average_met_minutes", "float"),
            ("class_5_min", "text"),
            ("contributors", "json"),
            ("day", "date"),
            ("equivalent_walking_distance", "int"),
            ("high_activity_met_minutes", "int"),
            ("high_activity_time", "int"),
            ("inactivity_alerts", "int"),
            ("low_activity_met_minutes", "int"),
            ("low_activity_time", "int"),
            ("medium_activity_met_minutes", "int"),
            ("medium_activity_time", "int"),
            ("met", "json"),
            ("meters_to_target", "int"),
            ("non_wear_time", "int"),
            ("resting_time", "int"),
            ("score", "int"),
            ("sedentary_met_minutes", "int"),
            ("sedentary_time", "int"),
            ("steps", "int"),
            ("target_calories", "int"),
            ("target_meters", "int"),
            ("timestamp", "text"),
            ("total_calories", "int"),
        ),
    ),
    Endpoint(
        name="daily_spo2",
        path="/v2/usercollection/daily_spo2",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("breathing_disturbance_index", "int"),
            ("day", "date"),
            ("spo2_percentage", "json"),
        ),
    ),
    Endpoint(
        name="daily_stress",
        path="/v2/usercollection/daily_stress",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("day", "date"),
            ("day_summary", "text"),
            ("recovery_high", "int"),
            ("stress_high", "int"),
        ),
    ),
    Endpoint(
        name="daily_resilience",
        path="/v2/usercollection/daily_resilience",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("day", "date"),
            ("contributors", "json"),
            ("level", "text"),
        ),
    ),
    Endpoint(
        name="daily_cardiovascular_age",
        path="/v2/usercollection/daily_cardiovascular_age",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("day", "date"),
            ("pulse_wave_velocity", "float"),
            ("vascular_age", "int"),
        ),
    ),
    Endpoint(
        name="vo2_max",
        path="/v2/usercollection/vO2_max",
        kind="date",
        alias_path="/v2/usercollection/vo2_max",
        fields=_fields(
            ("id", "text"),
            ("day", "date"),
            ("timestamp", "text"),
            ("vo2_max", "int"),
        ),
    ),
    Endpoint(
        name="workout",
        path="/v2/usercollection/workout",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("activity", "text"),
            ("calories", "float"),
            ("day", "date"),
            ("distance", "float"),
            ("end_datetime", "text"),
            ("intensity", "text"),
            ("label", "text"),
            ("source", "text"),
            ("start_datetime", "text"),
        ),
    ),
    Endpoint(
        name="session",
        path="/v2/usercollection/session",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("day", "date"),
            ("end_datetime", "text"),
            ("heart_rate", "json"),
            ("heart_rate_variability", "json"),
            ("mood", "text"),
            ("motion_count", "json"),
            ("start_datetime", "text"),
            ("type", "text"),
        ),
    ),
    Endpoint(
        name="enhanced_tag",
        path="/v2/usercollection/enhanced_tag",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("tag_type_code", "text"),
            ("start_time", "text"),
            ("end_time", "text"),
            ("start_day", "date"),
            ("end_day", "date"),
            ("comment", "text"),
            ("custom_name", "text"),
        ),
    ),
    Endpoint(
        name="tag",
        path="/v2/usercollection/tag",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("day", "date"),
            ("text", "text"),
            ("timestamp", "text"),
            ("tags", "json"),
        ),
    ),
    Endpoint(
        name="sleep_time",
        path="/v2/usercollection/sleep_time",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("day", "date"),
            ("optimal_bedtime", "json"),
            ("recommendation", "text"),
            ("status", "text"),
        ),
    ),
    Endpoint(
        name="rest_mode_period",
        path="/v2/usercollection/rest_mode_period",
        kind="date",
        fields=_fields(
            ("id", "text"),
            ("end_day", "date"),
            ("end_time", "text"),
            ("episodes", "json"),
            ("start_day", "date"),
            ("start_time", "text"),
        ),
    ),
    Endpoint(
        name="heartrate",
        path="/v2/usercollection/heartrate",
        kind="datetime",
        fields=_fields(
            ("timestamp", "text"),
            ("timestamp_unix", "int"),
            ("bpm", "int"),
            ("source", "text"),
        ),
    ),
    Endpoint(
        name="ring_battery_level",
        path="/v2/usercollection/ring_battery_level",
        kind="datetime",
        fields=_fields(
            ("timestamp", "text"),
            ("timestamp_unix", "int"),
            ("charging", "bool"),
            ("in_charger", "bool"),
            ("level", "int"),
        ),
    ),
    Endpoint(
        name="ring_configuration",
        path="/v2/usercollection/ring_configuration",
        kind="none",
        fields=_fields(
            ("id", "text"),
            ("color", "text"),
            ("design", "text"),
            ("firmware_version", "text"),
            ("hardware_type", "text"),
            ("set_up_at", "text"),
            ("size", "int"),
        ),
    ),
    Endpoint(
        name="personal_info",
        path="/v2/usercollection/personal_info",
        kind="none",
        opt_in=True,
        fields=_fields(
            ("id", "text"),
            ("age", "int"),
            ("weight", "float"),
            ("height", "float"),
            ("biological_sex", "text"),
            ("email", "text"),
        ),
    ),
)
