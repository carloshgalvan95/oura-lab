"""Environment parameters read from context and variables."""

from __future__ import annotations

import aws_cdk as cdk
import pytest

from oura_lab_backend.config import InfraConfigError, load_config


def test_defaults_are_dev_and_safe() -> None:
    """No input gives dev, schedules off, MFA off, on-demand billing."""
    config = load_config(cdk.App(), environ={})
    assert config.name == "dev"
    assert (config.schedule_enabled, config.mfa, config.table_billing) == (
        False,
        "off",
        "on_demand",
    )
    assert config.sync_subs == ("synthetic-user-a",)
    assert config.env_prefix == "oura-lab/dev"


def test_environment_variable_selects_the_environment_and_context_wins() -> None:
    """Context first, then the variable, then dev."""
    assert load_config(cdk.App(), environ={"OURA_LAB_INFRA_ENV": "prod"}).name == "prod"
    app = cdk.App(context={"env": "dev"})
    assert load_config(app, environ={"OURA_LAB_INFRA_ENV": "prod"}).name == "dev"


def test_prod_defaults_to_no_scheduled_users() -> None:
    """User ids are private, so prod starts with none."""
    config = load_config(cdk.App(context={"env": "prod"}), environ={})
    assert config.sync_subs == ()
    assert config.is_prod


@pytest.mark.parametrize(
    "context",
    [
        {"env": "staging"},
        {"mfa": "sms"},
        {"table_billing": "free"},
        {"sync_rate_hours": "0"},
        {"sync_rate_hours": "x"},
        {"schedule_enabled": "maybe"},
        {"sync_subs": "ok-1,../bad"},
        {"sync_subs": "has space"},
    ],
)
def test_invalid_values_are_rejected(context: dict[str, str]) -> None:
    """A bad value stops synth with a clear error instead of a guess."""
    with pytest.raises(InfraConfigError):
        load_config(cdk.App(context=dict(context)), environ={})


def test_valid_overrides_are_applied() -> None:
    """Every tunable can be set from context."""
    config = load_config(
        cdk.App(
            context={
                "env": "prod",
                "mfa": "optional",
                "schedule_enabled": "true",
                "sync_subs": "aaaa-1, bbbb-2",
                "budget_limit_usd": "20",
                "consent_text_version": "v2",
            }
        ),
        environ={},
    )
    assert config.mfa == "optional"
    assert config.schedule_enabled is True
    assert config.sync_subs == ("aaaa-1", "bbbb-2")
    assert (config.budget_limit_usd, config.consent_text_version) == (20, "v2")
