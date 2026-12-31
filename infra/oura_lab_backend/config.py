"""Environment parameters for the backend stack.

The environment name comes from the CDK context value ``env`` or from the
``OURA_LAB_INFRA_ENV`` variable and defaults to ``dev``. Other values come from
CDK context (``-c name=value``) and have safe defaults. Values that are private
to a deployment are not here. They are CloudFormation parameters with no
default, see ``stack.py``.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from constructs import Construct

from oura_lab.backend.identity import parse_sub

EnvName = Literal["dev", "prod"]
MfaMode = Literal["off", "optional", "required"]
Billing = Literal["on_demand", "provisioned"]

ENV_NAMES: tuple[EnvName, ...] = ("dev", "prod")
ENV_VARIABLE = "OURA_LAB_INFRA_ENV"
REGION = "us-east-1"
SYNTHETIC_DEV_SUB = "synthetic-user-a"


class InfraConfigError(Exception):
    """Raised when a context value is not valid."""


@dataclass(frozen=True)
class EnvironmentConfig:
    """Everything that differs between environments or is tunable without code.

    Attributes:
        name: ``dev`` or ``prod``.
        table_billing: On-demand, or small provisioned capacity.
        table_read_units: Read capacity when provisioned.
        table_write_units: Write capacity when provisioned.
        mfa: Cognito MFA mode. Off by default because Essentials support is unverified.
        schedule_enabled: Whether the sync schedules are enabled when synthesized.
        sync_rate_hours: Hours between two sync runs of one user.
        sync_subs: Users to schedule. Private for ``prod``, a synthetic user for ``dev``.
        sync_daily_invocation_limit: Alarm threshold for sync invocations per day.
        api_client_error_threshold: Alarm threshold for 4xx responses in five minutes.
        throttle_rate_limit: Steady requests per second for the whole API.
        throttle_burst_limit: Burst requests for the whole API.
        sync_memory_mb: Fixed memory of the sync function.
        sync_reserved_concurrency: Reserved concurrency of the sync function, or ``None``.
        consent_text_version: The consent text version now in force.
        oura_scopes: Space-separated Oura scopes requested at connect.
        budget_limit_usd: Monthly cost budget.
    """

    name: EnvName
    table_billing: Billing = "on_demand"
    table_read_units: int = 5
    table_write_units: int = 5
    mfa: MfaMode = "off"
    schedule_enabled: bool = False
    sync_rate_hours: int = 12
    sync_subs: tuple[str, ...] = ()
    sync_daily_invocation_limit: int = 6
    api_client_error_threshold: int = 10
    throttle_rate_limit: int = 5
    throttle_burst_limit: int = 10
    sync_memory_mb: int = 2048
    # Accounts with the default Lambda quota of 10 concurrent executions cannot reserve
    # concurrency, so it stays None until the quota is raised above 10.
    sync_reserved_concurrency: int | None = None
    consent_text_version: str = "v2"
    oura_scopes: str = (
        "daily heartrate workout session tag spo2 heart_health personal ring_configuration"
    )
    budget_limit_usd: int = 10

    @property
    def is_prod(self) -> bool:
        """Return whether data resources are retained on stack deletion."""
        return self.name == "prod"

    @property
    def env_prefix(self) -> str:
        """Return the secret name prefix, for example ``oura-lab/dev``."""
        return f"oura-lab/{self.name}"

    @property
    def resource_prefix(self) -> str:
        """Return the prefix of physical names, for example ``oura-lab-dev``."""
        return f"oura-lab-{self.name}"


def load_config(scope: Construct, environ: Mapping[str, str] | None = None) -> EnvironmentConfig:
    """Read the environment configuration from context and variables.

    Args:
        scope: Any construct. Its node provides the CDK context.
        environ: A mapping to read instead of the process environment.

    Returns:
        The configuration.

    Raises:
        InfraConfigError: When a value is invalid.
    """
    env = os.environ if environ is None else environ

    def context(name: str) -> str | None:
        value = scope.node.try_get_context(name)
        return None if value is None else str(value)

    raw_name = context("env") or env.get(ENV_VARIABLE) or "dev"
    if raw_name not in ENV_NAMES:
        raise InfraConfigError(f"env must be one of {', '.join(ENV_NAMES)}")
    name: EnvName = raw_name
    default_subs = (SYNTHETIC_DEV_SUB,) if name == "dev" else ()
    subs_text = context("sync_subs")
    subs = default_subs if subs_text is None else _subs(subs_text)
    defaults = EnvironmentConfig(name=name)
    return EnvironmentConfig(
        name=name,
        table_billing=_choice(context("table_billing"), ("on_demand", "provisioned"), "on_demand"),
        table_read_units=_positive(context("table_read_units"), defaults.table_read_units),
        table_write_units=_positive(context("table_write_units"), defaults.table_write_units),
        mfa=_choice(context("mfa"), ("off", "optional", "required"), "off"),
        schedule_enabled=_flag(context("schedule_enabled")),
        sync_rate_hours=_positive(context("sync_rate_hours"), defaults.sync_rate_hours),
        sync_subs=subs,
        sync_daily_invocation_limit=_positive(
            context("sync_daily_invocation_limit"), defaults.sync_daily_invocation_limit
        ),
        api_client_error_threshold=_positive(
            context("api_client_error_threshold"), defaults.api_client_error_threshold
        ),
        throttle_rate_limit=_positive(context("throttle_rate_limit"), defaults.throttle_rate_limit),
        throttle_burst_limit=_positive(
            context("throttle_burst_limit"), defaults.throttle_burst_limit
        ),
        consent_text_version=context("consent_text_version") or defaults.consent_text_version,
        oura_scopes=context("oura_scopes") or defaults.oura_scopes,
        budget_limit_usd=_positive(context("budget_limit_usd"), defaults.budget_limit_usd),
    )


def _subs(text: str) -> tuple[str, ...]:
    found: list[str] = []
    for part in text.split(","):
        item = part.strip()
        if item == "":
            continue
        if parse_sub(item) is None:
            raise InfraConfigError(
                "sync_subs must be comma-separated user ids of letters, digits, hyphens"
            )
        found.append(item)
    return tuple(found)


def _choice[T: str](value: str | None, allowed: tuple[T, ...], default: T) -> T:
    if value is None:
        return default
    for option in allowed:
        if value == option:
            return option
    raise InfraConfigError(f"value must be one of {', '.join(allowed)}")


def _positive(value: str | None, default: int) -> int:
    if value is None:
        return default
    if not value.isdecimal() or int(value) < 1:
        raise InfraConfigError("numeric context values must be positive integers")
    return int(value)


def _flag(value: str | None) -> bool:
    if value is None:
        return False
    if value.lower() in ("true", "1", "yes"):
        return True
    if value.lower() in ("false", "0", "no"):
        return False
    raise InfraConfigError("flag context values must be true or false")
