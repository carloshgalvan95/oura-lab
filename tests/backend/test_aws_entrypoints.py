"""The Lambda entrypoints wired to stubbed AWS clients."""

from __future__ import annotations

import io
import json
import subprocess
import sys
from collections.abc import Iterator
from contextlib import ExitStack
from typing import Any

import pytest
from botocore.response import StreamingBody
from botocore.stub import Stubber
from tests.backend import aws_support
from tests.backend.backend_support import FIXTURES, USER_A, check, event, load_fixture

from oura_lab.backend.aws import (
    lambda_api_read,
    lambda_connect,
    lambda_delete,
    lambda_sync,
    wiring,
)
from oura_lab.backend.snapshot_builder import WarehouseSnapshotBuilder
from oura_lab.backend.sync_job import FixtureSnapshotBuilder
from oura_lab.backend.system import SystemClock
from oura_lab.config import ConfigError

ENVIRONMENT = {
    "OURA_LAB_ENV_PREFIX": "oura-lab/dev",
    "OURA_LAB_CONSENT_VERSION": "2026-12",
    "OURA_LAB_LOG_SALT": "synthetic-salt",
    "OURA_LAB_APP_RETURN_URI": "example-app://return",
    "OURA_LAB_OURA_REDIRECT_URI": "https://api.example.invalid/oauth/oura/callback",
    "OURA_LAB_OURA_SCOPES": "daily",
    "OURA_LAB_TABLE_NAME": "synthetic-table",
    "OURA_LAB_BUCKET_NAME": "synthetic-bucket",
    "OURA_LAB_USER_POOL_ID": "synthetic-pool",
    "OURA_LAB_ENV_NAME": "dev",
    "OURA_LAB_SNAPSHOT_FIXTURE": str(FIXTURES / "normal_day.json"),
}
CONSENT_ITEM = {
    "text_version": {"S": "2026-12"},
    "scopes": {"L": [{"S": "daily"}]},
    "accepted_at": {"N": "1"},
}


class Stubs:
    """The active stubbers of one test, by service."""

    def __init__(self, stack: ExitStack) -> None:
        self.s3 = stack.enter_context(Stubber(aws_support.s3()))
        self.dynamodb = stack.enter_context(Stubber(aws_support.dynamodb()))
        self.secrets = stack.enter_context(Stubber(aws_support.secretsmanager()))
        self.cognito = stack.enter_context(Stubber(aws_support.cognito()))

    def assert_done(self) -> None:
        """Fail when a queued response was never used."""
        for stubber in (self.s3, self.dynamodb, self.secrets, self.cognito):
            stubber.assert_no_pending_responses()


@pytest.fixture(autouse=True)
def configured(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for name, value in ENVIRONMENT.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(wiring, "s3_client", aws_support.s3)
    monkeypatch.setattr(wiring, "dynamodb_client", aws_support.dynamodb)
    monkeypatch.setattr(wiring, "secrets_client", aws_support.secretsmanager)
    monkeypatch.setattr(wiring, "cognito_client", aws_support.cognito)
    for module in (lambda_api_read, lambda_connect, lambda_delete, lambda_sync):
        module._deps.cache_clear()
    yield
    for module in (lambda_api_read, lambda_connect, lambda_delete, lambda_sync):
        module._deps.cache_clear()


@pytest.fixture
def stubs() -> Iterator[Stubs]:
    with ExitStack() as stack:
        yield Stubs(stack)


def test_api_read_serves_a_snapshot_through_the_real_adapters(
    stubs: Stubs, capsys: pytest.CaptureFixture[str]
) -> None:
    """Consent comes from the table, the snapshot from S3, and the body matches the schema."""
    document = load_fixture("normal_day.json")
    stubs.dynamodb.add_response("get_item", {"Item": CONSENT_ITEM})
    stubs.s3.add_response(
        "get_object",
        {"Body": _body(json.dumps(document).encode())},
        {"Bucket": "synthetic-bucket", "Key": f"users/{USER_A}/snapshots/latest.json"},
    )
    response = lambda_api_read.lambda_handler(event("GET /v1/snapshot/latest"), object())
    assert check(response, 200, "snapshot.schema.json") == document
    stubs.assert_done()
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert line["route"] == "GET /v1/snapshot/latest"
    assert line["status"] == 200
    assert USER_A not in json.dumps(line)


def test_api_read_never_builds_a_secrets_client(monkeypatch: pytest.MonkeyPatch) -> None:
    """The read Lambda has no token access, so its wiring cannot ask for one."""

    def refuse() -> object:
        raise AssertionError("api-read must not create a Secrets Manager client")

    monkeypatch.setattr(wiring, "secrets_client", refuse)
    deps = lambda_api_read._deps()
    assert not hasattr(deps, "vault")
    assert not hasattr(deps, "credentials")


def test_connect_starts_an_authorization(stubs: Stubs) -> None:
    """Consent is read, the state is stored, and the app credentials give the client id."""
    stubs.dynamodb.add_response("get_item", {"Item": CONSENT_ITEM})
    stubs.dynamodb.add_response("put_item", {})
    stubs.secrets.add_response(
        "get_secret_value",
        {"SecretString": json.dumps({"client_id": "client-1", "client_secret": "shh-1"})},
        {"SecretId": "oura-lab/dev/oura-app"},
    )
    response = lambda_connect.lambda_handler(event("POST /v1/oura/connect"), object())
    body = check(response, 200, "connect.schema.json")
    assert "client_id=client-1" in body["authorize_url"]
    assert "code_challenge_method=S256" in body["authorize_url"]
    assert "shh-1" not in response["body"]
    stubs.assert_done()


def test_callback_with_a_bad_state_touches_no_service(stubs: Stubs) -> None:
    """An unknown-shape state is a 400 before any AWS request or token exchange."""
    response = lambda_connect.lambda_handler(
        event("GET /oauth/oura/callback", sub=None, query={"state": "bad", "code": "c"}),
        object(),
    )
    assert response["statusCode"] == 400
    stubs.assert_done()


def test_delete_runs_every_step_in_order(stubs: Stubs) -> None:
    """Disconnect, tokens, objects, items, then the account."""
    stubs.dynamodb.add_client_error(
        "update_item", service_error_code="ConditionalCheckFailedException"
    )
    stubs.secrets.add_client_error(
        "get_secret_value", service_error_code="ResourceNotFoundException"
    )
    stubs.secrets.add_response(
        "delete_secret",
        {},
        {
            "SecretId": f"oura-lab/dev/users/{USER_A}/oura-tokens",
            "ForceDeleteWithoutRecovery": True,
        },
    )
    stubs.s3.add_response("list_object_versions", {})
    stubs.dynamodb.add_response("query", {"Items": []})
    stubs.cognito.add_response(
        "admin_delete_user", {}, {"UserPoolId": "synthetic-pool", "Username": USER_A}
    )
    response = lambda_delete.lambda_handler(event("DELETE /v1/me/data"), object())
    assert check(response, 200, "ack.schema.json") == {"schema_version": "1", "done": True}
    stubs.assert_done()


def test_sync_rejects_a_bad_sub_before_any_request(stubs: Stubs) -> None:
    """The scheduler payload is checked with the same shape rule."""
    assert lambda_sync.lambda_handler({"sub": "../other"}, object()) == {"status": "invalid_input"}
    stubs.assert_done()


def test_sync_exits_cleanly_when_the_lease_is_held(stubs: Stubs) -> None:
    """A busy lease is a clean exit, and nothing else is read."""
    stubs.dynamodb.add_client_error(
        "put_item", service_error_code="ConditionalCheckFailedException"
    )
    assert lambda_sync.lambda_handler({"sub": USER_A}, object()) == {"status": "lease_busy"}
    stubs.assert_done()


def test_sync_builds_real_snapshots_by_default() -> None:
    """The fixture path is set in this environment, and it is still not used without the opt-in."""
    builder = lambda_sync._deps().builder
    assert isinstance(builder, WarehouseSnapshotBuilder)


def test_sync_snapshot_builder_selection() -> None:
    """The fixture builder needs an explicit opt-in and a path. Anything else is refused."""
    clock = SystemClock()
    fixture = {"OURA_LAB_SNAPSHOT_BUILDER": "fixture", **ENVIRONMENT}
    assert isinstance(lambda_sync.snapshot_builder(clock, fixture), FixtureSnapshotBuilder)
    assert isinstance(lambda_sync.snapshot_builder(clock, {}), WarehouseSnapshotBuilder)
    explicit = {"OURA_LAB_SNAPSHOT_BUILDER": " Warehouse "}
    assert isinstance(lambda_sync.snapshot_builder(clock, explicit), WarehouseSnapshotBuilder)
    with pytest.raises(ConfigError, match="OURA_LAB_SNAPSHOT_FIXTURE"):
        lambda_sync.snapshot_builder(clock, {"OURA_LAB_SNAPSHOT_BUILDER": "fixture"})
    with pytest.raises(ConfigError, match="warehouse or fixture"):
        lambda_sync.snapshot_builder(clock, {"OURA_LAB_SNAPSHOT_BUILDER": "other"})


def test_missing_configuration_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """A deployment without a table name fails on the first call."""
    monkeypatch.delenv("OURA_LAB_TABLE_NAME")
    with pytest.raises(ConfigError, match="OURA_LAB_TABLE_NAME"):
        lambda_api_read.lambda_handler(event("GET /v1/status"), object())


@pytest.mark.parametrize("module", ["lambda_api_read", "lambda_connect", "lambda_delete"])
def test_zip_lambdas_import_without_duckdb(module: str) -> None:
    """The zip package has no DuckDB, so these entrypoints must not need it."""
    code = (
        "import sys; sys.modules['duckdb'] = None; "
        f"import oura_lab.backend.aws.{module} as m; print(m.lambda_handler.__name__)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "lambda_handler"


def _body(payload: bytes) -> Any:
    return StreamingBody(io.BytesIO(payload), len(payload))
