"""Plant a defect and show the check fails. A check that cannot fail proves nothing."""

from __future__ import annotations

import pytest
from aws_cdk import aws_iam as iam
from aws_cdk import aws_s3 as s3
from tests.infra import template_checks as checks
from tests.infra.synth import build_stack, synthesize


def test_untouched_stack_passes_every_check() -> None:
    """The baseline the planted tests start from."""
    doc = synthesize(build_stack(env="dev"))
    checks.assert_bucket_private(doc)
    checks.assert_api_read_has_no_secret_access(doc)
    checks.assert_no_wildcard_resources(doc)


def test_turning_block_public_access_off_is_caught() -> None:
    """One flipped setting on the bucket fails the bucket check."""
    stack = build_stack(env="dev")
    bucket = stack.bucket.node.default_child
    assert isinstance(bucket, s3.CfnBucket)
    bucket.public_access_block_configuration = s3.CfnBucket.PublicAccessBlockConfigurationProperty(
        block_public_acls=True,
        block_public_policy=False,
        ignore_public_acls=True,
        restrict_public_buckets=True,
    )
    with pytest.raises(AssertionError, match="BlockPublicPolicy"):
        checks.assert_bucket_private(synthesize(stack))


def test_giving_api_read_secret_access_is_caught() -> None:
    """A secret permission on the read role fails the read check."""
    stack = build_stack(env="dev")
    stack.api_read_role.add_to_policy(
        iam.PolicyStatement(
            actions=["secretsmanager:GetSecretValue"], resources=[stack.app_secret.secret_arn]
        )
    )
    with pytest.raises(AssertionError, match="secretsmanager"):
        checks.assert_api_read_has_no_secret_access(synthesize(stack))


def test_a_wildcard_resource_is_caught() -> None:
    """An allow on every resource fails the wildcard check."""
    stack = build_stack(env="dev")
    stack.sync_role.add_to_policy(iam.PolicyStatement(actions=["s3:GetObject"], resources=["*"]))
    with pytest.raises(AssertionError, match="wildcard resource"):
        checks.assert_no_wildcard_resources(synthesize(stack))


def test_the_checks_see_a_role_that_does_not_exist() -> None:
    """A renamed role is an error, not a silent pass."""
    doc = synthesize(build_stack(env="dev"))
    with pytest.raises(AssertionError, match="no role named"):
        checks.role_statements(doc, "oura-lab-dev-missing")
