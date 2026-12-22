"""The Oura Lab backend stack (ADR 0012 to 0014).

Everything is derived from ``EnvironmentConfig``. No account id, ARN, pool id,
or domain is written here. Values private to a deployment are CloudFormation
parameters with no default, so ``cdk synth`` needs no credential and no
context lookup.
"""

from __future__ import annotations

import json
from pathlib import Path

from aws_cdk import (
    ArnFormat,
    Aws,
    CfnOutput,
    CfnParameter,
    Duration,
    RemovalPolicy,
    Stack,
    Tags,
)
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_authorizers as authorizers
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_budgets as budgets
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cw_actions
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_ecr_assets as ecr_assets
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_scheduler as scheduler
from aws_cdk import aws_secretsmanager as secretsmanager
from aws_cdk import aws_sns as sns
from constructs import Construct

from oura_lab.backend import keys
from oura_lab_backend.config import EnvironmentConfig

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = REPO_ROOT / "src"
SYNC_DOCKERFILE = "infra/sync/Dockerfile"
SYNC_FIXTURE_PATH = "/var/task/fixtures/snapshot.json"
LOG_RETENTION = logs.RetentionDays.TWO_WEEKS
ZIP_EXCLUDES = ["**/__pycache__", "**/*.pyc", "**/*.egg-info"]

PARAMETER_NAMES = (
    "LogSalt",
    "AppReturnUri",
    "OuraRedirectUri",
    "CognitoCallbackUri",
    "BudgetAlertEmail",
)


class BackendStack(Stack):
    """Storage, auth, API, functions, schedule, alarms, and budget for one environment."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config: EnvironmentConfig,
        **kwargs: object,
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            termination_protection=config.is_prod,
            **kwargs,  # type: ignore[arg-type]
        )
        self.config = config
        self._removal = RemovalPolicy.RETAIN if config.is_prod else RemovalPolicy.DESTROY
        self._declare_parameters()
        self._create_storage()
        self._create_secret()
        self._create_auth()
        self._create_functions()
        self._create_api()
        self._create_schedules()
        self._create_alarms()
        self._create_budget()
        self._create_outputs()
        Tags.of(self).add("project", "oura-lab")
        Tags.of(self).add("env", config.name)

    def _declare_parameters(self) -> None:
        self.log_salt = CfnParameter(
            self,
            "LogSalt",
            type="String",
            no_echo=True,
            min_length=16,
            description="Salt for the short user reference in log lines.",
        )
        self.app_return_uri = CfnParameter(
            self,
            "AppReturnUri",
            type="String",
            description="Custom scheme URI the Oura callback redirects to. No query.",
        )
        self.oura_redirect_uri = CfnParameter(
            self,
            "OuraRedirectUri",
            type="String",
            description="The callback URL registered with Oura. Known after the first deploy.",
        )
        self.cognito_callback_uri = CfnParameter(
            self,
            "CognitoCallbackUri",
            type="String",
            description="Custom scheme URI the Cognito authorization code returns to.",
        )
        self.budget_email = CfnParameter(
            self,
            "BudgetAlertEmail",
            type="String",
            allowed_pattern=r"[^@\s]+@[^@\s]+",
            description="Address for budget alerts.",
        )

    def _create_storage(self) -> None:
        config = self.config
        self.bucket = s3.Bucket(
            self,
            "DataBucket",
            bucket_name=f"{config.resource_prefix}-{Aws.ACCOUNT_ID}",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            versioned=True,
            removal_policy=self._removal,
        )
        provisioned = config.table_billing == "provisioned"
        self.table = dynamodb.Table(
            self,
            "UserTable",
            table_name=config.resource_prefix,
            partition_key=dynamodb.Attribute(name="pk", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="sk", type=dynamodb.AttributeType.STRING),
            billing_mode=(
                dynamodb.BillingMode.PROVISIONED
                if provisioned
                else dynamodb.BillingMode.PAY_PER_REQUEST
            ),
            read_capacity=config.table_read_units if provisioned else None,
            write_capacity=config.table_write_units if provisioned else None,
            time_to_live_attribute="expires_at",
            point_in_time_recovery_specification=dynamodb.PointInTimeRecoverySpecification(
                point_in_time_recovery_enabled=False
            ),
            removal_policy=self._removal,
        )

    def _create_secret(self) -> None:
        self.app_secret = secretsmanager.Secret(
            self,
            "OuraAppSecret",
            secret_name=keys.app_credentials_secret_name(self.config.env_prefix),
            description="Oura client id and secret. Set the real value privately after deploy.",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                secret_string_template=json.dumps({"client_id": "set-privately"}),
                generate_string_key="client_secret",
            ),
            removal_policy=self._removal,
        )

    def _create_auth(self) -> None:
        config = self.config
        mfa = {
            "off": cognito.Mfa.OFF,
            "optional": cognito.Mfa.OPTIONAL,
            "required": cognito.Mfa.REQUIRED,
        }[config.mfa]
        self.user_pool = cognito.UserPool(
            self,
            "UserPool",
            user_pool_name=config.resource_prefix,
            feature_plan=cognito.FeaturePlan.ESSENTIALS,
            self_sign_up_enabled=False,
            sign_in_aliases=cognito.SignInAliases(email=True),
            mfa=mfa,
            mfa_second_factor=(
                None if config.mfa == "off" else cognito.MfaSecondFactor(otp=True, sms=False)
            ),
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY,
            removal_policy=self._removal,
        )
        self.user_pool_domain = self.user_pool.add_domain(
            "UserPoolDomain",
            cognito_domain=cognito.CognitoDomainOptions(
                domain_prefix=f"{config.resource_prefix}-{Aws.ACCOUNT_ID}"
            ),
        )
        self.user_pool_client = self.user_pool.add_client(
            "AppClient",
            user_pool_client_name=f"{config.resource_prefix}-app",
            generate_secret=False,
            auth_flows=cognito.AuthFlow(),
            o_auth=cognito.OAuthSettings(
                flows=cognito.OAuthFlows(authorization_code_grant=True),
                scopes=[cognito.OAuthScope.OPENID],
                callback_urls=[self.cognito_callback_uri.value_as_string],
                logout_urls=[self.cognito_callback_uri.value_as_string],
            ),
            supported_identity_providers=[cognito.UserPoolClientIdentityProvider.COGNITO],
            prevent_user_existence_errors=True,
        )
        cfn_client = self.user_pool_client.node.default_child
        assert isinstance(cfn_client, cognito.CfnUserPoolClient)
        # Without this CloudFormation turns on SRP and custom auth. Only the
        # authorization code flow and refresh are needed.
        cfn_client.explicit_auth_flows = ["ALLOW_REFRESH_TOKEN_AUTH"]

    def _log_group(self, name: str) -> logs.LogGroup:
        return logs.LogGroup(
            self,
            f"{_pascal(name)}Logs",
            log_group_name=f"/{self.config.resource_prefix}/{name}",
            retention=LOG_RETENTION,
            removal_policy=self._removal,
        )

    def _role(self, name: str, log_group: logs.LogGroup) -> iam.Role:
        role = iam.Role(
            self,
            f"{_pascal(name)}Role",
            role_name=f"{self.config.resource_prefix}-{name}",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
        )
        log_group.grant_write(role)
        return role

    def _environment(self) -> dict[str, str]:
        config = self.config
        return {
            "OURA_LAB_ENV_PREFIX": config.env_prefix,
            "OURA_LAB_ENV_NAME": config.name,
            "OURA_LAB_CONSENT_VERSION": config.consent_text_version,
            "OURA_LAB_LOG_SALT": self.log_salt.value_as_string,
            "OURA_LAB_APP_RETURN_URI": self.app_return_uri.value_as_string,
            "OURA_LAB_OURA_REDIRECT_URI": self.oura_redirect_uri.value_as_string,
            "OURA_LAB_OURA_SCOPES": config.oura_scopes,
            "OURA_LAB_TABLE_NAME": self.table.table_name,
            "OURA_LAB_BUCKET_NAME": self.bucket.bucket_name,
        }

    def _zip_function(
        self,
        name: str,
        handler: str,
        role: iam.Role,
        log_group: logs.LogGroup,
        extra_environment: dict[str, str] | None = None,
    ) -> lambda_.Function:
        return lambda_.Function(
            self,
            f"{_pascal(name)}Function",
            function_name=f"{self.config.resource_prefix}-{name}",
            runtime=lambda_.Runtime.PYTHON_3_13,
            architecture=lambda_.Architecture.ARM_64,
            handler=handler,
            code=lambda_.Code.from_asset(str(SOURCE_DIR), exclude=ZIP_EXCLUDES),
            memory_size=256,
            timeout=Duration.seconds(10),
            role=role,
            log_group=log_group,
            environment={**self._environment(), **(extra_environment or {})},
        )

    def _secret_arn(self, resource_name: str) -> str:
        return self.format_arn(
            service="secretsmanager",
            resource="secret",
            resource_name=resource_name,
            arn_format=ArnFormat.COLON_RESOURCE_NAME,
        )

    def _create_functions(self) -> None:
        config = self.config
        bucket_arn = self.bucket.bucket_arn
        table_arn = self.table.table_arn
        user_secrets = self._secret_arn(f"{config.env_prefix}/users/*")
        app_secret = self.app_secret.secret_arn

        read_logs = self._log_group("api-read")
        self.api_read_role = self._role("api-read", read_logs)
        self.api_read_role.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:GetObject"],
                resources=[self.bucket.arn_for_objects("users/*/snapshots/*")],
            )
        )
        self.api_read_role.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:ListBucket"],
                resources=[bucket_arn],
                conditions={"StringLike": {"s3:prefix": ["users/*/snapshots/*"]}},
            )
        )
        self.api_read_role.add_to_policy(
            iam.PolicyStatement(
                actions=["dynamodb:GetItem"],
                resources=[table_arn],
                conditions={"ForAllValues:StringLike": {"dynamodb:LeadingKeys": ["USER#*"]}},
            )
        )
        self.api_read = self._zip_function(
            "api-read",
            "oura_lab.backend.aws.lambda_api_read.lambda_handler",
            self.api_read_role,
            read_logs,
        )

        connect_logs = self._log_group("oura-connect")
        self.connect_role = self._role("oura-connect", connect_logs)
        self.connect_role.add_to_policy(
            iam.PolicyStatement(
                actions=["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem"]
                + ["dynamodb:DeleteItem"],
                resources=[table_arn],
            )
        )
        self.connect_role.add_to_policy(
            iam.PolicyStatement(actions=["secretsmanager:GetSecretValue"], resources=[app_secret])
        )
        self.connect_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "secretsmanager:CreateSecret",
                    "secretsmanager:GetSecretValue",
                    "secretsmanager:PutSecretValue",
                    "secretsmanager:TagResource",
                ],
                resources=[user_secrets],
            )
        )
        self.oura_connect = self._zip_function(
            "oura-connect",
            "oura_lab.backend.aws.lambda_connect.lambda_handler",
            self.connect_role,
            connect_logs,
        )

        delete_logs = self._log_group("me-delete")
        self.delete_role = self._role("me-delete", delete_logs)
        self.delete_role.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:DeleteObject", "s3:DeleteObjectVersion"],
                resources=[self.bucket.arn_for_objects("users/*")],
            )
        )
        self.delete_role.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:ListBucketVersions"],
                resources=[bucket_arn],
                conditions={"StringLike": {"s3:prefix": ["users/*"]}},
            )
        )
        self.delete_role.add_to_policy(
            iam.PolicyStatement(
                actions=["dynamodb:Query", "dynamodb:UpdateItem", "dynamodb:DeleteItem"],
                resources=[table_arn],
            )
        )
        self.delete_role.add_to_policy(
            iam.PolicyStatement(
                actions=["secretsmanager:GetSecretValue", "secretsmanager:DeleteSecret"],
                resources=[user_secrets],
            )
        )
        self.delete_role.add_to_policy(
            iam.PolicyStatement(
                actions=["cognito-idp:AdminDeleteUser"],
                resources=[self.user_pool.user_pool_arn],
            )
        )
        self.me_delete = self._zip_function(
            "me-delete",
            "oura_lab.backend.aws.lambda_delete.lambda_handler",
            self.delete_role,
            delete_logs,
            {"OURA_LAB_USER_POOL_ID": self.user_pool.user_pool_id},
        )

        sync_logs = self._log_group("sync")
        self.sync_role = self._role("sync", sync_logs)
        self.sync_role.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:GetObject", "s3:PutObject"],
                resources=[self.bucket.arn_for_objects("users/*")],
            )
        )
        self.sync_role.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:ListBucket"],
                resources=[bucket_arn],
                conditions={"StringLike": {"s3:prefix": ["users/*"]}},
            )
        )
        self.sync_role.add_to_policy(
            iam.PolicyStatement(
                actions=["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem"]
                + ["dynamodb:DeleteItem"],
                resources=[table_arn],
            )
        )
        self.sync_role.add_to_policy(
            iam.PolicyStatement(
                actions=["secretsmanager:GetSecretValue", "secretsmanager:PutSecretValue"],
                resources=[user_secrets],
            )
        )
        self.sync_role.add_to_policy(
            iam.PolicyStatement(actions=["secretsmanager:GetSecretValue"], resources=[app_secret])
        )
        self.sync = lambda_.DockerImageFunction(
            self,
            "SyncFunction",
            function_name=f"{config.resource_prefix}-sync",
            code=lambda_.DockerImageCode.from_image_asset(
                str(REPO_ROOT),
                file=SYNC_DOCKERFILE,
                platform=ecr_assets.Platform.LINUX_ARM64,
            ),
            architecture=lambda_.Architecture.ARM_64,
            memory_size=config.sync_memory_mb,
            timeout=Duration.minutes(5),
            reserved_concurrent_executions=config.sync_reserved_concurrency,
            role=self.sync_role,
            log_group=sync_logs,
            environment={
                **self._environment(),
                "OURA_LAB_SNAPSHOT_FIXTURE": SYNC_FIXTURE_PATH,
            },
        )

    def _create_api(self) -> None:
        config = self.config
        issuer = self.user_pool.user_pool_provider_url
        authorizer = authorizers.HttpJwtAuthorizer(
            "CognitoAuthorizer",
            issuer,
            jwt_audience=[self.user_pool_client.user_pool_client_id],
        )
        self.api = apigw.HttpApi(
            self,
            "HttpApi",
            api_name=config.resource_prefix,
            default_authorizer=authorizer,
        )
        stage = self.api.default_stage
        if stage is not None:
            cfn_stage = stage.node.default_child
            assert isinstance(cfn_stage, apigw.CfnStage)
            cfn_stage.default_route_settings = apigw.CfnStage.RouteSettingsProperty(
                throttling_rate_limit=config.throttle_rate_limit,
                throttling_burst_limit=config.throttle_burst_limit,
            )
        read = integrations.HttpLambdaIntegration("ApiReadIntegration", self.api_read)
        connect = integrations.HttpLambdaIntegration("OuraConnectIntegration", self.oura_connect)
        delete = integrations.HttpLambdaIntegration("MeDeleteIntegration", self.me_delete)
        get, post, remove = apigw.HttpMethod.GET, apigw.HttpMethod.POST, apigw.HttpMethod.DELETE
        routes = (
            ("/v1/snapshot/latest", get, read),
            ("/v1/status", get, read),
            ("/v1/me/consent", get, read),
            ("/v1/blocks/{id}", get, read),
            ("/v1/oura/connect", post, connect),
            ("/v1/me/disconnect", post, delete),
            ("/v1/me/data", remove, delete),
        )
        for path, method, integration in routes:
            self.api.add_routes(path=path, methods=[method], integration=integration)
        self.api.add_routes(
            path="/oauth/oura/callback",
            methods=[get],
            integration=connect,
            authorizer=apigw.HttpNoneAuthorizer(),
        )

    def _create_schedules(self) -> None:
        config = self.config
        self.schedules: list[scheduler.CfnSchedule] = []
        if not config.sync_subs:
            return
        role = iam.Role(
            self,
            "SchedulerRole",
            role_name=f"{config.resource_prefix}-scheduler",
            assumed_by=iam.ServicePrincipal("scheduler.amazonaws.com"),
        )
        role.add_to_policy(
            iam.PolicyStatement(
                actions=["lambda:InvokeFunction"], resources=[self.sync.function_arn]
            )
        )
        unit = "hour" if config.sync_rate_hours == 1 else "hours"
        for index, sub in enumerate(config.sync_subs, start=1):
            self.schedules.append(
                scheduler.CfnSchedule(
                    self,
                    f"SyncSchedule{index}",
                    name=f"{config.resource_prefix}-sync-{index}",
                    schedule_expression=f"rate({config.sync_rate_hours} {unit})",
                    state="ENABLED" if config.schedule_enabled else "DISABLED",
                    flexible_time_window=scheduler.CfnSchedule.FlexibleTimeWindowProperty(
                        mode="OFF"
                    ),
                    target=scheduler.CfnSchedule.TargetProperty(
                        arn=self.sync.function_arn,
                        role_arn=role.role_arn,
                        input=json.dumps({"sub": sub}),
                        retry_policy=scheduler.CfnSchedule.RetryPolicyProperty(
                            maximum_retry_attempts=0
                        ),
                    ),
                )
            )

    def _create_alarms(self) -> None:
        config = self.config
        self.alarm_topic = sns.Topic(
            self, "AlarmTopic", topic_name=f"{config.resource_prefix}-alarms"
        )
        action = cw_actions.SnsAction(self.alarm_topic)
        alarms = {
            "SyncErrorsAlarm": cloudwatch.Alarm(
                self,
                "SyncErrorsAlarm",
                alarm_name=f"{config.resource_prefix}-sync-errors",
                metric=self.sync.metric_errors(period=Duration.hours(1), statistic="Sum"),
                threshold=1,
                evaluation_periods=1,
                comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
                treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            ),
            "SyncInvocationsAlarm": cloudwatch.Alarm(
                self,
                "SyncInvocationsAlarm",
                alarm_name=f"{config.resource_prefix}-sync-invocations",
                metric=self.sync.metric_invocations(period=Duration.days(1), statistic="Sum"),
                threshold=config.sync_daily_invocation_limit,
                evaluation_periods=1,
                comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
                treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            ),
            "ApiClientErrorsAlarm": cloudwatch.Alarm(
                self,
                "ApiClientErrorsAlarm",
                alarm_name=f"{config.resource_prefix}-api-4xx",
                metric=self.api.metric_client_error(period=Duration.minutes(5), statistic="Sum"),
                threshold=config.api_client_error_threshold,
                evaluation_periods=1,
                comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
                treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            ),
        }
        for alarm in alarms.values():
            alarm.add_alarm_action(action)

    def _create_budget(self) -> None:
        config = self.config
        subscriber = budgets.CfnBudget.SubscriberProperty(
            subscription_type="EMAIL", address=self.budget_email.value_as_string
        )

        def notification(
            kind: str, threshold: int, threshold_type: str
        ) -> budgets.CfnBudget.NotificationWithSubscribersProperty:
            return budgets.CfnBudget.NotificationWithSubscribersProperty(
                notification=budgets.CfnBudget.NotificationProperty(
                    notification_type=kind,
                    comparison_operator="GREATER_THAN",
                    threshold=threshold,
                    threshold_type=threshold_type,
                ),
                subscribers=[subscriber],
            )

        budget_name = f"{config.resource_prefix}-monthly"
        budget = budgets.CfnBudget(
            self,
            "MonthlyBudget",
            budget=budgets.CfnBudget.BudgetDataProperty(
                budget_name=budget_name,
                budget_type="COST",
                time_unit="MONTHLY",
                budget_limit=budgets.CfnBudget.SpendProperty(
                    amount=config.budget_limit_usd, unit="USD"
                ),
            ),
            notifications_with_subscribers=[
                notification("ACTUAL", 50, "PERCENTAGE"),
                notification("ACTUAL", 80, "PERCENTAGE"),
                notification("ACTUAL", 100, "PERCENTAGE"),
                notification("FORECASTED", 100, "PERCENTAGE"),
                notification("FORECASTED", config.budget_limit_usd // 2, "ABSOLUTE_VALUE"),
            ],
        )
        self.sync_deny_policy = iam.ManagedPolicy(
            self,
            "SyncDenyPolicy",
            managed_policy_name=f"{config.resource_prefix}-sync-deny",
            statements=[
                iam.PolicyStatement(
                    effect=iam.Effect.DENY,
                    actions=["secretsmanager:GetSecretValue", "secretsmanager:PutSecretValue"],
                    resources=[self._secret_arn(f"{config.env_prefix}/*")],
                )
            ],
        )
        action_role = iam.Role(
            self,
            "BudgetActionRole",
            role_name=f"{config.resource_prefix}-budget-action",
            assumed_by=iam.ServicePrincipal("budgets.amazonaws.com"),
        )
        action_role.add_to_policy(
            iam.PolicyStatement(
                actions=["iam:AttachRolePolicy", "iam:DetachRolePolicy"],
                resources=[self.sync_role.role_arn],
                conditions={
                    "ArnEquals": {"iam:PolicyARN": self.sync_deny_policy.managed_policy_arn}
                },
            )
        )
        action = budgets.CfnBudgetsAction(
            self,
            "StopSyncAction",
            budget_name=budget_name,
            notification_type="ACTUAL",
            action_type="APPLY_IAM_POLICY",
            action_threshold=budgets.CfnBudgetsAction.ActionThresholdProperty(
                type="PERCENTAGE", value=100
            ),
            definition=budgets.CfnBudgetsAction.DefinitionProperty(
                iam_action_definition=budgets.CfnBudgetsAction.IamActionDefinitionProperty(
                    policy_arn=self.sync_deny_policy.managed_policy_arn,
                    roles=[self.sync_role.role_name],
                )
            ),
            execution_role_arn=action_role.role_arn,
            approval_model="AUTOMATIC",
            subscribers=[
                budgets.CfnBudgetsAction.SubscriberProperty(
                    type="EMAIL", address=self.budget_email.value_as_string
                )
            ],
        )
        action.add_resource_dependency(budget)

    def _create_outputs(self) -> None:
        CfnOutput(self, "ApiEndpoint", value=self.api.api_endpoint)
        CfnOutput(self, "UserPoolId", value=self.user_pool.user_pool_id)
        CfnOutput(self, "UserPoolClientId", value=self.user_pool_client.user_pool_client_id)
        CfnOutput(self, "CognitoDomain", value=self.user_pool_domain.base_url())
        CfnOutput(self, "DataBucketName", value=self.bucket.bucket_name)
        CfnOutput(self, "TableName", value=self.table.table_name)
        CfnOutput(self, "SyncFunctionName", value=self.sync.function_name)


def _pascal(text: str) -> str:
    return "".join(part.capitalize() for part in text.split("-") if part)
