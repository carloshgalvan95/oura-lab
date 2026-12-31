"""The v1 API contract matches its schemas, fixtures, and the brief validator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012
from tests.generate_api_fixtures import fixtures
from tests.test_repo_hygiene import forbidden_substrings

from oura_lab.validate import validate_document

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "api" / "schemas"
FIXTURES = ROOT / "tests" / "fixtures" / "api"
OPENAPI = ROOT / "api" / "openapi.yaml"
USER_ID_NAMES = frozenset({"user", "user_id", "userid", "sub", "cognito_sub"})


def _registry() -> Registry[Any]:
    resources: list[tuple[str, Resource[Any]]] = []
    for path in SCHEMAS.glob("*.json"):
        contents = json.loads(path.read_text(encoding="utf-8"))
        resource: Resource[Any] = Resource.from_contents(
            contents,
            default_specification=DRAFT202012,
        )
        resources.append((path.name, resource))
        resources.append((path.resolve().as_uri(), resource))
    return Registry().with_resources(resources)


def _validator(name: str) -> Draft202012Validator:
    path = SCHEMAS / name
    schema = json.loads(path.read_text(encoding="utf-8"))
    return Draft202012Validator(schema, registry=_registry())


def _examples(node: object) -> list[object]:
    found: list[object] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "example":
                found.append(value)
            else:
                found.extend(_examples(value))
    elif isinstance(node, list):
        for item in node:
            found.extend(_examples(item))
    return found


def test_committed_fixtures_match_the_generator() -> None:
    """The files on disk are the seeded generator output."""
    for name, payload in fixtures().items():
        written = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
        assert written == payload


def test_fixtures_match_their_schemas() -> None:
    """Each fixture validates, and an unknown chart type does not."""
    snapshot = _validator("snapshot.schema.json")
    status = _validator("status.schema.json")
    consent = _validator("consent.schema.json")
    for name, payload in fixtures().items():
        if name.startswith("status_"):
            status.validate(payload)
        elif name.startswith("consent_"):
            consent.validate(payload)
        else:
            snapshot.validate(payload)
    normal = fixtures()["normal_day.json"]
    assert isinstance(normal, dict)
    blocks = list(normal["blocks"])
    blocks.append({"type": "table", "id": "grid", "n": 1, "early": False, "headers": ["a"]})
    try:
        snapshot.validate({**normal, "blocks": blocks})
    except Exception as error:
        assert "oneOf" in str(error) or error.__class__.__name__ == "ValidationError"
    else:
        raise AssertionError("a table block was accepted")


def test_unknown_key_is_additive() -> None:
    """An extra key on a valid block still validates inside v1."""
    snapshot = _validator("snapshot.schema.json")
    payload = fixtures()["normal_day.json"]
    assert isinstance(payload, dict)
    blocks = list(payload["blocks"])
    first = dict(blocks[0])
    first["caption"] = "synthetic extra"
    blocks[0] = first
    snapshot.validate({**payload, "blocks": blocks})


def test_sleep_domain_schema_is_additive_and_rejects_bad_shapes() -> None:
    """A snapshot without domains is valid, and a bad sleep domain is not."""
    snapshot = _validator("snapshot.schema.json")
    payload = fixtures()["normal_day.json"]
    assert isinstance(payload, dict)
    without = {key: value for key, value in payload.items() if key != "domains"}
    snapshot.validate(without)

    def broken(change: dict[str, object]) -> dict[str, object]:
        sleep = dict(payload["domains"]["sleep"])
        sleep.update(change)
        return {**payload, "domains": {"sleep": sleep}}

    for change in (
        {"id": "rest"},
        {"hypnogram": ["1253"]},
        {"hypnogram_step_min": 30},
        {"sleep_score": [80]},
        {"nap_count": [1.5]},
        {"days": []},
    ):
        errors = list(snapshot.iter_errors(broken(change)))
        assert errors, change


def test_night_vitals_domain_schema_is_additive_and_rejects_bad_shapes() -> None:
    """The vitals domain validates as committed, and bad shapes do not."""
    snapshot = _validator("snapshot.schema.json")
    payload = fixtures()["detail_long_90.json"]
    assert isinstance(payload, dict)
    snapshot.validate(payload)
    lean = {key: value for key, value in payload["domains"].items() if key != "night_vitals"}
    snapshot.validate({**payload, "domains": lean})

    def broken(change: dict[str, object]) -> dict[str, object]:
        vitals = dict(payload["domains"]["night_vitals"])
        vitals.update(change)
        return {**payload, "domains": {"night_vitals": vitals}}

    for change in (
        {"id": "sleep"},
        {"overnight_step_s": 60},
        {"overnight_hr_bpm": [[50.5]]},
        {"hrv_base_low": "low"},
        {"average_hrv_ms": ["x"]},
        {"temperature_deviation": [0.1]},
        {"days": []},
    ):
        errors = list(snapshot.iter_errors(broken(change)))
        assert errors, change


def test_activity_domain_schema_is_additive_and_rejects_bad_shapes() -> None:
    """The activity domain validates as committed and without its optional parts."""
    snapshot = _validator("snapshot.schema.json")
    payload = fixtures()["detail_long_90.json"]
    assert isinstance(payload, dict)
    snapshot.validate(payload)
    lean = {key: value for key, value in payload["domains"].items() if key != "activity"}
    snapshot.validate({**payload, "domains": lean})
    sparse = fixtures()["detail_sparse.json"]
    assert isinstance(sparse, dict)
    snapshot.validate(sparse)
    assert "stress_min" not in sparse["domains"]["activity"]

    def broken(change: dict[str, object]) -> dict[str, object]:
        activity = dict(payload["domains"]["activity"])
        activity.update(change)
        return {**payload, "domains": {"activity": activity}}

    for change in (
        {"id": "stress"},
        {"step_count": [1.5]},
        {"step_count": [-1]},
        {"stress_summary": ["calm"]},
        {"resilience_level": ["great"]},
        {"rest_mode_periods": []},
        {"rest_mode_periods": [{"start": "2024-06-01"}]},
        {"rest_mode_periods": [{"start": "2024-06-01", "end": None, "note": "x"}]},
        {"class_5_min": ["016"]},
        {"class_5_min": ["1" * 289]},
        {"class_step_min": 10},
        {"class_start_min": 0},
        {"days": []},
    ):
        errors = list(snapshot.iter_errors(broken(change)))
        assert errors, change
    lone = dict(payload["domains"]["activity"])
    del lone["recovery_min"]
    assert list(snapshot.iter_errors({**payload, "domains": {"activity": lone}}))


def test_heart_domain_schema_is_additive_and_rejects_bad_shapes() -> None:
    """The heart domain validates as committed and without its optional parts."""
    snapshot = _validator("snapshot.schema.json")
    payload = fixtures()["detail_long_90.json"]
    assert isinstance(payload, dict)
    snapshot.validate(payload)
    lean = {key: value for key, value in payload["domains"].items() if key != "heart"}
    snapshot.validate({**payload, "domains": lean})
    sparse = fixtures()["detail_sparse.json"]
    assert isinstance(sparse, dict)
    snapshot.validate(sparse)
    assert "workouts" not in sparse["domains"]["heart"]

    def broken(change: dict[str, object]) -> dict[str, object]:
        heart = dict(payload["domains"]["heart"])
        heart.update(change)
        return {**payload, "domains": {"heart": heart}}

    for change in (
        {"id": "workout"},
        {"hr_min_bpm": [1.5]},
        {"hr_max_bpm": [10]},
        {"hr_avg_awake_bpm": ["x"]},
        {"hr_step_s": 60},
        {"workouts": [{"day": "2024-06-01"}]},
        {"days": []},
    ):
        errors = list(snapshot.iter_errors(broken(change)))
        assert errors, change


def test_openapi_examples_and_shape() -> None:
    """The OpenAPI document is v1, has no user id, and its examples validate."""
    document = yaml.safe_load(OPENAPI.read_text(encoding="utf-8"))
    assert document["openapi"].startswith("3.1")
    paths = document["paths"]
    expected = {
        "/v1/snapshot/latest",
        "/v1/status",
        "/v1/me/consent",
        "/v1/oura/connect",
        "/v1/me/data",
        "/v1/me/disconnect",
        "/v1/blocks/{id}",
    }
    assert set(paths) == expected
    blob = json.dumps(document).casefold()
    for name in USER_ID_NAMES:
        assert f'"{name}"' not in blob
    scheme = document["components"]["securitySchemes"]["bearerAuth"]
    assert scheme["type"] == "http"
    assert scheme["scheme"] == "bearer"
    by_ref = {
        "./schemas/snapshot.schema.json": _validator("snapshot.schema.json"),
        "./schemas/status.schema.json": _validator("status.schema.json"),
        "./schemas/consent.schema.json": _validator("consent.schema.json"),
        "./schemas/consent-request.schema.json": _validator("consent-request.schema.json"),
        "./schemas/connect.schema.json": _validator("connect.schema.json"),
        "./schemas/ack.schema.json": _validator("ack.schema.json"),
        "./schemas/error.schema.json": _validator("error.schema.json"),
        "./schemas/chart-block.schema.json": _validator("chart-block.schema.json"),
    }
    for path_item in paths.values():
        for operation in path_item.values():
            if not isinstance(operation, dict):
                continue
            for param in operation.get("parameters", []):
                assert isinstance(param, dict)
                assert str(param.get("name", "")).casefold() not in USER_ID_NAMES
            request_body = operation.get("requestBody")
            if request_body is not None:
                content = request_body["content"]["application/json"]
                by_ref[content["schema"]["$ref"]].validate(content["example"])
            for response in operation["responses"].values():
                content = response["content"]["application/json"]
                validator = by_ref[content["schema"]["$ref"]]
                validator.validate(content["example"])
                Draft202012Validator.check_schema(
                    json.loads((ROOT / "api" / content["schema"]["$ref"][2:]).read_text())
                )


def test_validator_rejects_table_and_app_metric_keys() -> None:
    """The brief validator still rejects a table key and an app-score field."""
    source = ROOT / "tests" / "fixtures" / "synthetic_valid_brief.json"
    document = json.loads(source.read_text(encoding="utf-8"))
    assert validate_document(document).ok
    planted_table = json.loads(source.read_text(encoding="utf-8"))
    planted_table["c"].append({"id": "grid", "headers": ["a"], "n": 1, "early": False})
    table_result = validate_document(planted_table)
    assert not table_result.ok
    assert any("table-like" in issue.message for issue in table_result.issues)
    planted_metric = json.loads(source.read_text(encoding="utf-8"))
    planted_metric["score"] = 1
    metric_result = validate_document(planted_metric)
    assert not metric_result.ok
    assert any("Oura app field" in issue.message for issue in metric_result.issues)


def test_new_contract_keys_are_not_denied() -> None:
    """Optional detail keys are not on the block deny list."""
    common = json.loads((SCHEMAS / "block-common.schema.json").read_text(encoding="utf-8"))
    denied = set(common["propertyNames"]["not"]["enum"])
    added = {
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
    assert added.isdisjoint(denied)


def test_fixtures_avoid_hygiene_needles() -> None:
    """Fixture text does not contain a hygiene needle."""
    raw = json.dumps(fixtures())
    for needle in forbidden_substrings():
        assert needle not in raw
