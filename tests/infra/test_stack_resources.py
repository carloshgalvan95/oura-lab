"""Resource properties of the synthesized stack for dev and prod."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from tests.infra import template_checks as checks
from tests.infra.synth import template, template_for_config

from oura_lab_backend.config import EnvironmentConfig

ENVS = ["dev", "prod"]


@pytest.mark.parametrize("env", ENVS)
def test_bucket_is_private_encrypted_and_versioned(env: str) -> None:
    """Block Public Access on all four settings, SSE-S3, versioning, and TLS only."""
    doc = template(env=env)
    checks.assert_bucket_private(doc)
    policy = checks.one(doc, "AWS::S3::BucketPolicy")["PolicyDocument"]["Statement"]
    deny = [s for s in policy if s["Effect"] == "Deny"]
    assert any(s["Condition"] == {"Bool": {"aws:SecureTransport": "false"}} for s in deny)


@pytest.mark.parametrize(("env", "policy"), [("dev", "Delete"), ("prod", "Retain")])
def test_data_resources_follow_the_removal_policy(env: str, policy: str) -> None:
    """dev is disposable and prod keeps its data when the stack goes."""
    doc = template(env=env)
    for resource_type in (
        "AWS::S3::Bucket",
        "AWS::DynamoDB::Table",
        "AWS::SecretsManager::Secret",
        "AWS::Cognito::UserPool",
    ):
        (resource,) = checks.resources_of(doc, resource_type).values()
        assert resource["DeletionPolicy"] == policy, resource_type


@pytest.mark.parametrize("env", ENVS)
def test_table_has_ttl_no_pitr_and_default_encryption(env: str) -> None:
    """One table, TTL on expires_at, point-in-time recovery off, no customer key."""
    doc = template(env=env)
    table = checks.one(doc, "AWS::DynamoDB::Table")
    assert table["KeySchema"] == [
        {"AttributeName": "pk", "KeyType": "HASH"},
        {"AttributeName": "sk", "KeyType": "RANGE"},
    ]
    assert table["TimeToLiveSpecification"] == {"AttributeName": "expires_at", "Enabled": True}
    assert table["PointInTimeRecoverySpecification"] == {"PointInTimeRecoveryEnabled": False}
    assert table["BillingMode"] == "PAY_PER_REQUEST"
    assert "SSESpecification" not in table


def test_table_can_be_small_and_provisioned() -> None:
    """Provisioned capacity is a parameter."""
    table = checks.one(
        template(env="dev", table_billing="provisioned", table_read_units="3"),
        "AWS::DynamoDB::Table",
    )
    assert table["ProvisionedThroughput"] == {"ReadCapacityUnits": 3, "WriteCapacityUnits": 5}


@pytest.mark.parametrize("env", ENVS)
def test_nothing_the_adrs_exclude_is_created(env: str) -> None:
    """No customer key, VPC, NAT, CloudFront, queue, or second bucket."""
    doc = template(env=env)
    types = {resource["Type"] for resource in doc["Resources"].values()}
    banned_prefixes = ("AWS::KMS", "AWS::EC2", "AWS::CloudFront", "AWS::SQS", "AWS::RDS")
    assert [t for t in types if t.startswith(banned_prefixes)] == []
    assert len(checks.resources_of(doc, "AWS::S3::Bucket")) == 1
    assert len(checks.resources_of(doc, "AWS::DynamoDB::Table")) == 1


@pytest.mark.parametrize("env", ENVS)
def test_app_secret_sits_under_the_environment_prefix(env: str) -> None:
    """The stack creates the app credential secret only. User secrets come from connect."""
    doc = template(env=env)
    secret = checks.one(doc, "AWS::SecretsManager::Secret")
    assert secret["Name"] == f"oura-lab/{env}/oura-app"


@pytest.mark.parametrize("env", ENVS)
def test_cognito_is_closed_and_the_client_is_public(env: str) -> None:
    """Essentials, admin-created users only, no secret, authorization code with PKCE."""
    doc = template(env=env)
    pool = checks.one(doc, "AWS::Cognito::UserPool")
    assert pool["UserPoolTier"] == "ESSENTIALS"
    assert pool["AdminCreateUserConfig"] == {"AllowAdminCreateUserOnly": True}
    assert pool["MfaConfiguration"] == "OFF"
    client = checks.one(doc, "AWS::Cognito::UserPoolClient")
    assert client["GenerateSecret"] is False
    assert client["AllowedOAuthFlows"] == ["code"]
    assert client["AllowedOAuthFlowsUserPoolClient"] is True
    assert client["ExplicitAuthFlows"] == ["ALLOW_REFRESH_TOKEN_AUTH"]
    assert client["SupportedIdentityProviders"] == ["COGNITO"]


@pytest.mark.parametrize("env", ENVS)
def test_hosted_ui_domain_derives_from_prefix_and_account(env: str) -> None:
    """The Hosted UI domain is the resource prefix plus the account token, and is exported."""
    doc = template(env=env)
    domain = checks.one(doc, "AWS::Cognito::UserPoolDomain")
    assert domain["Domain"] == {"Fn::Join": ["", [f"oura-lab-{env}-", {"Ref": "AWS::AccountId"}]]}
    pool_id = next(iter(checks.resources_of(doc, "AWS::Cognito::UserPool")))
    assert domain["UserPoolId"] == {"Ref": pool_id}
    domain_id = next(iter(checks.resources_of(doc, "AWS::Cognito::UserPoolDomain")))
    assert doc["Outputs"]["CognitoDomain"]["Value"] == {
        "Fn::Join": ["", ["https://", {"Ref": domain_id}, ".auth.us-east-1.amazoncognito.com"]]
    }
    assert len(checks.resources_of(doc, "AWS::Cognito::UserPoolDomain")) == 1


@pytest.mark.parametrize(("mode", "expected"), [("optional", "OPTIONAL"), ("required", "ON")])
def test_mfa_is_a_parameter(mode: str, expected: str) -> None:
    """MFA is off by default and TOTP only when turned on."""
    pool = checks.one(template(env="dev", mfa=mode), "AWS::Cognito::UserPool")
    assert pool["MfaConfiguration"] == expected
    assert pool["EnabledMfas"] == ["SOFTWARE_TOKEN_MFA"]


@pytest.mark.parametrize("env", ENVS)
def test_http_api_routes_and_authorizers(env: str) -> None:
    """The eight client routes use the JWT authorizer, the callback has none, and no CORS."""
    doc = template(env=env)
    api = checks.one(doc, "AWS::ApiGatewayV2::Api")
    assert api["ProtocolType"] == "HTTP"
    assert "CorsConfiguration" not in api
    routes = {
        route["Properties"]["RouteKey"]: route["Properties"]["AuthorizationType"]
        for route in checks.resources_of(doc, "AWS::ApiGatewayV2::Route").values()
    }
    assert routes == {
        "GET /v1/snapshot/latest": "JWT",
        "GET /v1/status": "JWT",
        "GET /v1/me/consent": "JWT",
        "GET /v1/blocks/{id}": "JWT",
        "POST /v1/me/consent": "JWT",
        "POST /v1/oura/connect": "JWT",
        "POST /v1/me/disconnect": "JWT",
        "DELETE /v1/me/data": "JWT",
        "GET /oauth/oura/callback": "NONE",
    }
    authorizer = checks.one(doc, "AWS::ApiGatewayV2::Authorizer")
    assert authorizer["AuthorizerType"] == "JWT"
    assert authorizer["IdentitySource"] == ["$request.header.Authorization"]
    client_id = next(iter(checks.resources_of(doc, "AWS::Cognito::UserPoolClient")))
    pool_id = next(iter(checks.resources_of(doc, "AWS::Cognito::UserPool")))
    assert authorizer["JwtConfiguration"] == {
        "Audience": [{"Ref": client_id}],
        "Issuer": {"Fn::GetAtt": [pool_id, "ProviderURL"]},
    }


def test_api_routes_match_the_contract_paths() -> None:
    """Every OpenAPI path and method has a route. The callback is the one extra."""
    import yaml

    spec = yaml.safe_load(Path("api/openapi.yaml").read_text(encoding="utf-8"))
    contract = {
        f"{method.upper()} {path}"
        for path, item in spec["paths"].items()
        for method in item
        if method in {"get", "post", "delete", "put", "patch"}
    }
    doc = template(env="dev")
    routes = {
        route["Properties"]["RouteKey"]
        for route in checks.resources_of(doc, "AWS::ApiGatewayV2::Route").values()
    }
    assert routes - contract == {"GET /oauth/oura/callback"}
    assert contract <= routes


def test_api_throttling_is_low_and_a_parameter() -> None:
    """The default stage carries rate and burst limits."""
    stage = checks.one(template(env="dev"), "AWS::ApiGatewayV2::Stage")
    assert stage["DefaultRouteSettings"] == {"ThrottlingBurstLimit": 10, "ThrottlingRateLimit": 5}
    tuned = checks.one(
        template(env="dev", throttle_rate_limit="2", throttle_burst_limit="3"),
        "AWS::ApiGatewayV2::Stage",
    )
    assert tuned["DefaultRouteSettings"] == {"ThrottlingBurstLimit": 3, "ThrottlingRateLimit": 2}


@pytest.mark.parametrize("env", ENVS)
def test_functions(env: str) -> None:
    """Three arm64 zip functions on Python 3.13, and a container sync, none reserved."""
    doc = template(env=env)
    functions = {
        fn["Properties"]["FunctionName"]: fn["Properties"]
        for fn in checks.resources_of(doc, "AWS::Lambda::Function").values()
    }
    assert set(functions) == {
        f"oura-lab-{env}-{name}" for name in ("api-read", "oura-connect", "me-delete", "sync")
    }
    handlers = {
        "api-read": "oura_lab.backend.aws.lambda_api_read.lambda_handler",
        "oura-connect": "oura_lab.backend.aws.lambda_connect.lambda_handler",
        "me-delete": "oura_lab.backend.aws.lambda_delete.lambda_handler",
    }
    for name, handler in handlers.items():
        props = functions[f"oura-lab-{env}-{name}"]
        assert props["Runtime"] == "python3.13"
        assert props["Architectures"] == ["arm64"]
        assert props["Handler"] == handler
        assert "ReservedConcurrentExecutions" not in props
    sync = functions[f"oura-lab-{env}-sync"]
    assert sync["PackageType"] == "Image"
    assert sync["Architectures"] == ["arm64"]
    assert "ReservedConcurrentExecutions" not in sync
    assert sync["MemorySize"] == 2048
    assert sync["Timeout"] == 300


def test_sync_reserved_concurrency_is_synthesized_when_configured() -> None:
    """An account with a raised Lambda quota can opt in to reserved concurrency."""
    config = replace(EnvironmentConfig(name="dev"), sync_reserved_concurrency=1)
    doc = template_for_config(config)
    (sync,) = (
        fn["Properties"]
        for fn in checks.resources_of(doc, "AWS::Lambda::Function").values()
        if fn["Properties"]["FunctionName"] == "oura-lab-dev-sync"
    )
    assert sync["ReservedConcurrentExecutions"] == 1


@pytest.mark.parametrize("env", ENVS)
def test_log_groups_keep_fourteen_days(env: str) -> None:
    """Retention is set by an explicit log group for each function."""
    groups = checks.resources_of(template(env=env), "AWS::Logs::LogGroup").values()
    assert len(groups) == 4
    assert {group["Properties"]["RetentionInDays"] for group in groups} == {14}
    assert {group["Properties"]["LogGroupName"] for group in groups} == {
        f"/oura-lab-{env}/{name}" for name in ("api-read", "oura-connect", "me-delete", "sync")
    }


def test_dev_schedule_is_disabled_by_default_and_never_retries() -> None:
    """A fixed rate, no retry, one synthetic user, and a parameter turns it on."""
    doc = template(env="dev")
    schedule = checks.one(doc, "AWS::Scheduler::Schedule")
    assert schedule["State"] == "DISABLED"
    assert schedule["ScheduleExpression"] == "rate(12 hours)"
    assert schedule["FlexibleTimeWindow"] == {"Mode": "OFF"}
    assert schedule["Target"]["RetryPolicy"] == {"MaximumRetryAttempts": 0}
    assert json.loads(schedule["Target"]["Input"]) == {"sub": "synthetic-user-a"}
    enabled = checks.one(
        template(env="dev", schedule_enabled="true", sync_rate_hours="1"),
        "AWS::Scheduler::Schedule",
    )
    assert enabled["State"] == "ENABLED"
    assert enabled["ScheduleExpression"] == "rate(1 hour)"


def test_prod_sync_rate_and_invocation_alarm_follow_context() -> None:
    """Every two hours is twelve runs a day per user, and the alarm limit moves with it."""
    doc = template(
        env="prod",
        sync_subs="aaaa-1111",
        sync_rate_hours="2",
        sync_daily_invocation_limit="16",
    )
    schedule = checks.one(doc, "AWS::Scheduler::Schedule")
    assert schedule["ScheduleExpression"] == "rate(2 hours)"
    alarms = {
        alarm["Properties"]["AlarmName"]: alarm["Properties"]
        for alarm in checks.resources_of(doc, "AWS::CloudWatch::Alarm").values()
    }
    assert alarms["oura-lab-prod-sync-invocations"]["Threshold"] == 16


def test_prod_has_no_schedule_until_users_are_configured() -> None:
    """User ids are private, so prod schedules nothing by default."""
    assert checks.resources_of(template(env="prod"), "AWS::Scheduler::Schedule") == {}
    doc = template(env="prod", sync_subs="aaaa-1111,bbbb-2222")
    inputs = [
        json.loads(s["Properties"]["Target"]["Input"])
        for s in checks.resources_of(doc, "AWS::Scheduler::Schedule").values()
    ]
    assert sorted(item["sub"] for item in inputs) == ["aaaa-1111", "bbbb-2222"]


@pytest.mark.parametrize("env", ENVS)
def test_alarms_notify_a_topic_with_no_subscription(env: str) -> None:
    """Sync errors, sync invocations per day, and API 4xx, all to one bare topic."""
    doc = template(env=env)
    alarms = {
        alarm["Properties"]["AlarmName"]: alarm["Properties"]
        for alarm in checks.resources_of(doc, "AWS::CloudWatch::Alarm").values()
    }
    assert set(alarms) == {
        f"oura-lab-{env}-{s}" for s in ("sync-errors", "sync-invocations", "api-4xx")
    }
    errors = alarms[f"oura-lab-{env}-sync-errors"]
    assert (errors["MetricName"], errors["Namespace"], errors["Threshold"]) == (
        "Errors",
        "AWS/Lambda",
        1,
    )
    invocations = alarms[f"oura-lab-{env}-sync-invocations"]
    assert (invocations["MetricName"], invocations["Period"], invocations["Threshold"]) == (
        "Invocations",
        86400,
        6,
    )
    api = alarms[f"oura-lab-{env}-api-4xx"]
    assert (api["MetricName"], api["Namespace"]) == ("4xx", "AWS/ApiGateway")
    for alarm in alarms.values():
        assert len(alarm["AlarmActions"]) == 1
    assert checks.resources_of(doc, "AWS::SNS::Subscription") == {}
    assert len(checks.resources_of(doc, "AWS::SNS::Topic")) == 1


@pytest.mark.parametrize("env", ENVS)
def test_budget_and_the_stop_action(env: str) -> None:
    """10 USD monthly, five notices, and one action at 100 percent that denies secrets to sync."""
    doc = template(env=env)
    budget = checks.one(doc, "AWS::Budgets::Budget")
    data = budget["Budget"]
    assert (data["BudgetType"], data["TimeUnit"]) == ("COST", "MONTHLY")
    assert data["BudgetLimit"] == {"Amount": 10, "Unit": "USD"}
    notices = {
        (
            item["Notification"]["NotificationType"],
            item["Notification"]["Threshold"],
            item["Notification"]["ThresholdType"],
        )
        for item in budget["NotificationsWithSubscribers"]
    }
    assert notices == {
        ("ACTUAL", 50, "PERCENTAGE"),
        ("ACTUAL", 80, "PERCENTAGE"),
        ("ACTUAL", 100, "PERCENTAGE"),
        ("FORECASTED", 100, "PERCENTAGE"),
        ("FORECASTED", 5, "ABSOLUTE_VALUE"),
    }
    action = checks.one(doc, "AWS::Budgets::BudgetsAction")
    assert action["ActionType"] == "APPLY_IAM_POLICY"
    assert action["NotificationType"] == "ACTUAL"
    assert action["ActionThreshold"] == {"Type": "PERCENTAGE", "Value": 100}
    assert action["ApprovalModel"] == "AUTOMATIC"
    assert action["BudgetName"] == data["BudgetName"]
    roles = action["Definition"]["IamActionDefinition"]["Roles"]
    assert checks.text(roles) == checks.text([{"Ref": checks.role_id(doc, f"oura-lab-{env}-sync")}])
    deny = checks.one(doc, "AWS::IAM::ManagedPolicy")["PolicyDocument"]["Statement"]
    assert [s["Effect"] for s in deny] == ["Deny"]
    assert set(deny[0]["Action"]) == {
        "secretsmanager:GetSecretValue",
        "secretsmanager:PutSecretValue",
    }


@pytest.mark.parametrize("env", ENVS)
def test_deployment_values_are_parameters_without_defaults(env: str) -> None:
    """Private values are never in the template. A deploy must supply them."""
    parameters = template(env=env)["Parameters"]
    private = (
        "LogSalt",
        "AppReturnUri",
        "OuraRedirectUri",
        "CognitoCallbackUri",
        "BudgetAlertEmail",
    )
    for name in private:
        assert "Default" not in parameters[name], name
    assert parameters["LogSalt"]["NoEcho"] is True
    functions = checks.resources_of(template(env=env), "AWS::Lambda::Function").values()
    for function in functions:
        variables = function["Properties"]["Environment"]["Variables"]
        assert variables["OURA_LAB_LOG_SALT"] == {"Ref": "LogSalt"}


@pytest.mark.parametrize("env", ENVS)
def test_tags_and_names_carry_the_environment(env: str) -> None:
    """Every taggable resource has project and env, and physical names include the env."""
    doc = template(env=env)
    for resource_type in (
        "AWS::S3::Bucket",
        "AWS::DynamoDB::Table",
        "AWS::Cognito::UserPool",
        "AWS::Lambda::Function",
        "AWS::SecretsManager::Secret",
        "AWS::SNS::Topic",
        "AWS::Logs::LogGroup",
        "AWS::IAM::Role",
    ):
        for resource in checks.resources_of(doc, resource_type).values():
            tags = resource["Properties"].get("Tags") or resource["Properties"].get("UserPoolTags")
            as_dict = tags if isinstance(tags, dict) else {t["Key"]: t["Value"] for t in tags}
            assert as_dict["project"] == "oura-lab", resource_type
            assert as_dict["env"] == env, resource_type
    bucket_name = checks.text(checks.one(doc, "AWS::S3::Bucket")["BucketName"])
    assert f"oura-lab-{env}-" in bucket_name
    assert checks.one(doc, "AWS::DynamoDB::Table")["TableName"] == f"oura-lab-{env}"


def test_prod_stack_has_termination_protection(tmp_path: Path) -> None:
    """Deleting the prod stack needs one extra step."""
    from tests.infra.synth import synth_to

    for env, expected in (("dev", False), ("prod", True)):
        directory = synth_to(tmp_path / env, env=env)
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        stack = manifest["artifacts"][f"oura-lab-{env}"]["properties"]
        assert stack.get("terminationProtection", False) is expected


def test_the_image_build_context_holds_only_the_allow_list(tmp_path: Path) -> None:
    """The staged Docker context has the package and the lock, and no other repository area."""
    from tests.infra.synth import synth_to

    directory = synth_to(tmp_path / "out", env="dev")
    assets = json.loads((directory / "oura-lab-dev.assets.json").read_text(encoding="utf-8"))
    (image,) = assets["dockerImages"].values()
    staged = directory / image["source"]["directory"]
    top = {path.name for path in staged.iterdir()}
    allowed = {".dockerignore", "pyproject.toml", "uv.lock", "README.md", "LICENSE"}
    assert top == allowed | {"src", "infra"}
    assert sorted(p.name for p in (staged / "infra").rglob("*") if p.is_file()) == ["Dockerfile"]


@pytest.mark.parametrize("env", ENVS)
def test_the_sync_function_builds_real_snapshots(env: str) -> None:
    """The deployed sync Lambda sets no snapshot selector or fixture, so it uses the warehouse."""
    doc = template(env=env)
    (sync,) = (
        function["Properties"]
        for function in checks.resources_of(doc, "AWS::Lambda::Function").values()
        if function["Properties"]["FunctionName"] == f"oura-lab-{env}-sync"
    )
    variables = sync["Environment"]["Variables"]
    assert not [name for name in variables if name.startswith("OURA_LAB_SNAPSHOT")]
    assert variables["OURA_LAB_BUCKET_NAME"] == {
        "Ref": next(iter(checks.resources_of(doc, "AWS::S3::Bucket")))
    }
