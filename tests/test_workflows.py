"""Structural guards on the workflows: infra CI never gets cloud credentials, deploy stays inert."""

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


def test_deploy_is_manual_and_disabled() -> None:
    """Only workflow_dispatch triggers it, and the job condition is false."""
    workflow = _load("deploy.yml")
    triggers = workflow[True] if True in workflow else workflow["on"]
    assert set(triggers) == {"workflow_dispatch"}
    job = workflow["jobs"]["deploy"]
    assert str(job["if"]).strip("${} ") == "false"
    assert "AWS_DEPLOY_ROLE_ARN" in str(job["steps"])
