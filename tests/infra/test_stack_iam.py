"""Least privilege per role, read from the synthesized template."""

from __future__ import annotations

import pytest
from tests.infra import template_checks as checks
from tests.infra.synth import template

ENVS = ["dev", "prod"]
LOGS = {"logs:CreateLogStream", "logs:PutLogEvents"}


def _statements(env: str, name: str) -> list[dict[str, object]]:
    return checks.role_statements(template(env=env), f"oura-lab-{env}-{name}")


@pytest.mark.parametrize("env", ENVS)
def test_api_read_reads_snapshots_and_two_table_items_only(env: str) -> None:
    """Read only on snapshot objects and GetItem on user partitions. No secret access."""
    statements = _statements(env, "api-read")
    assert checks.actions_of(statements) == LOGS | {
        "s3:GetObject",
        "s3:ListBucket",
        "dynamodb:GetItem",
    }
    objects = next(s for s in statements if s["Action"] == ["s3:GetObject"])
    assert "users/*/snapshots/*" in checks.text(objects["Resource"])
    table = next(s for s in statements if s["Action"] == ["dynamodb:GetItem"])
    assert table["Condition"] == {"ForAllValues:StringLike": {"dynamodb:LeadingKeys": ["USER#*"]}}
    checks.assert_api_read_has_no_secret_access(template(env=env))


@pytest.mark.parametrize("env", ENVS)
def test_oura_connect_reaches_secrets_and_the_table_but_not_data(env: str) -> None:
    """It reads the app secret, writes per-user secrets, and uses state and consent items."""
    statements = _statements(env, "oura-connect")
    assert checks.actions_of(statements) == LOGS | {
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:UpdateItem",
        "dynamodb:DeleteItem",
        "secretsmanager:GetSecretValue",
        "secretsmanager:CreateSecret",
        "secretsmanager:PutSecretValue",
        "secretsmanager:TagResource",
    }
    users = next(s for s in statements if "secretsmanager:CreateSecret" in s["Action"])
    assert f"secret:oura-lab/{env}/users/*" in checks.text(users["Resource"])
    app = next(s for s in statements if s["Action"] == ["secretsmanager:GetSecretValue"])
    assert "OuraAppSecret" in checks.text(app["Resource"])


@pytest.mark.parametrize("env", ENVS)
def test_me_delete_deletes_and_cannot_read_objects_or_write_secrets(env: str) -> None:
    """Delete objects and versions, user items, user secrets, and the Cognito user."""
    statements = _statements(env, "me-delete")
    assert checks.actions_of(statements) == LOGS | {
        "s3:DeleteObject",
        "s3:DeleteObjectVersion",
        "s3:ListBucketVersions",
        "dynamodb:Query",
        "dynamodb:UpdateItem",
        "dynamodb:DeleteItem",
        "secretsmanager:GetSecretValue",
        "secretsmanager:DeleteSecret",
        "cognito-idp:AdminDeleteUser",
    }
    cognito = next(s for s in statements if s["Action"] == ["cognito-idp:AdminDeleteUser"])
    assert "UserPool" in checks.text(cognito["Resource"])
    secrets = next(s for s in statements if "secretsmanager:DeleteSecret" in s["Action"])
    assert f"secret:oura-lab/{env}/users/*" in checks.text(secrets["Resource"])
    assert "OuraAppSecret" not in checks.text(secrets["Resource"])


@pytest.mark.parametrize("env", ENVS)
def test_sync_reads_and_writes_user_objects_and_token_secrets(env: str) -> None:
    """Objects, per-user token secrets, the app secret, and lease and status items."""
    statements = _statements(env, "sync")
    assert checks.actions_of(statements) == LOGS | {
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListBucket",
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:UpdateItem",
        "dynamodb:DeleteItem",
        "secretsmanager:GetSecretValue",
        "secretsmanager:PutSecretValue",
    }
    assert not {"secretsmanager:CreateSecret", "secretsmanager:DeleteSecret"} & checks.actions_of(
        statements
    )


def test_the_scheduler_can_invoke_only_sync() -> None:
    """The schedule role has one action on one function."""
    statements = checks.role_statements(template(env="dev"), "oura-lab-dev-scheduler")
    assert [s["Action"] for s in statements] == [["lambda:InvokeFunction"]]
    assert "SyncFunction" in checks.text(statements[0]["Resource"])


@pytest.mark.parametrize("env", ENVS)
def test_the_budget_action_can_only_attach_the_deny_policy_to_sync(env: str) -> None:
    """The budget role attaches one managed policy to one role."""
    statements = checks.role_statements(template(env=env), f"oura-lab-{env}-budget-action")
    assert [s["Action"] for s in statements] == [["iam:AttachRolePolicy", "iam:DetachRolePolicy"]]
    assert "SyncRole" in checks.text(statements[0]["Resource"])
    assert "iam:PolicyARN" in checks.text(statements[0]["Condition"])


@pytest.mark.parametrize("env", ENVS)
def test_no_statement_uses_a_wildcard_resource(env: str) -> None:
    """No allow statement in the stack names every resource."""
    checks.assert_no_wildcard_resources(template(env=env))


@pytest.mark.parametrize("env", ENVS)
def test_functions_run_as_their_own_roles(env: str) -> None:
    """Four functions, four distinct roles, none shared."""
    doc = template(env=env)
    functions = checks.resources_of(doc, "AWS::Lambda::Function").values()
    roles = [checks.text(function["Properties"]["Role"]) for function in functions]
    assert len(set(roles)) == 4
