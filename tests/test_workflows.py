"""Structural guards on the workflows: no cloud credentials in CI, deploy is manual."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def _load(name: str) -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    return loaded


def _permissions(node: dict[str, Any]) -> dict[str, str]:
    value = node.get("permissions", {})
    return value if isinstance(value, dict) else {}


def test_no_ci_job_can_request_an_oidc_token() -> None:
    """Neither the workflow nor any job of ci.yml has id-token write."""
    workflow = _load("ci.yml")
    assert "id-token" not in _permissions(workflow)
    for name, job in workflow["jobs"].items():
        assert "id-token" not in _permissions(job), name


def test_the_infra_job_exists_and_uses_no_aws_credentials_step() -> None:
    """The infra job synthesizes both environments and never configures credentials."""
    job = _load("ci.yml")["jobs"]["infra"]
    runs = " ".join(str(step.get("run", "")) for step in job["steps"])
    assert "synth -c env=dev" in runs
    assert "synth -c env=prod" in runs
    uses = [str(step.get("uses", "")) for step in job["steps"]]
    assert not any("configure-aws-credentials" in item for item in uses)


def test_deploy_is_manual_and_offers_dev_and_prod() -> None:
    """Only workflow_dispatch triggers it, both stacks can run, and values arrive through env."""
    workflow = _load("deploy.yml")
    triggers = workflow[True] if True in workflow else workflow["on"]
    assert set(triggers) == {"workflow_dispatch"}
    job = workflow["jobs"]["deploy"]
    assert "if" not in job
    assert workflow[True if True in workflow else "on"]["workflow_dispatch"]["inputs"][
        "environment"
    ]["options"] == ["dev", "prod"]
    assert job["runs-on"] == "ubuntu-24.04-arm"
    assert job["environment"] == "${{ inputs.environment }}"
    assert _permissions(job).get("id-token") == "write"

    steps = {step["name"]: step for step in job["steps"]}
    assume = steps["Assume the deploy role"]
    assert assume["with"]["role-to-assume"] == "${{ vars.AWS_DEPLOY_ROLE_ARN }}"
    assert assume["with"]["mask-aws-account-id"] is True

    deploy = steps["Deploy"]
    env = deploy["env"]
    assert env == {
        "DEPLOY_ENV": "${{ inputs.environment }}",
        "LOG_SALT": "${{ secrets.LOG_SALT }}",
        "BUDGET_ALERT_EMAIL": "${{ secrets.BUDGET_ALERT_EMAIL }}",
        "APP_RETURN_URI": "${{ vars.APP_RETURN_URI }}",
        "COGNITO_CALLBACK_URI": "${{ vars.COGNITO_CALLBACK_URI }}",
        "OURA_REDIRECT_URI": "${{ vars.OURA_REDIRECT_URI }}",
        "SYNC_SUBS": "${{ vars.SYNC_SUBS }}",
        "SCHEDULE_ENABLED": "${{ vars.SCHEDULE_ENABLED }}",
        "SYNC_RATE_HOURS": "${{ vars.SYNC_RATE_HOURS }}",
        "SYNC_DAILY_INVOCATION_LIMIT": "${{ vars.SYNC_DAILY_INVOCATION_LIMIT }}",
    }
    command = " ".join(str(deploy["run"]).split())
    assert "${{" not in command
    assert "--require-approval never" in command
    assert '-c "env=${DEPLOY_ENV}"' in command
    for parameter, variable in {
        "LogSalt": "LOG_SALT",
        "BudgetAlertEmail": "BUDGET_ALERT_EMAIL",
        "AppReturnUri": "APP_RETURN_URI",
        "CognitoCallbackUri": "COGNITO_CALLBACK_URI",
        "OuraRedirectUri": "OURA_REDIRECT_URI",
    }.items():
        assert f'--parameters "{parameter}=${{{variable}}}"' in command
    assert 'if [ -n "${SYNC_SUBS}" ]' in command
    assert 'context_args+=(-c "sync_subs=${SYNC_SUBS}")' in command
    assert 'if [ -n "${SCHEDULE_ENABLED}" ]' in command
    assert 'context_args+=(-c "schedule_enabled=${SCHEDULE_ENABLED}")' in command
    assert 'if [ -n "${SYNC_RATE_HOURS}" ]' in command
    assert 'context_args+=(-c "sync_rate_hours=${SYNC_RATE_HOURS}")' in command
    assert 'if [ -n "${SYNC_DAILY_INVOCATION_LIMIT}" ]' in command
    assert (
        'context_args+=(-c "sync_daily_invocation_limit=${SYNC_DAILY_INVOCATION_LIMIT}")' in command
    )
    assert '"${context_args[@]}"' in command
