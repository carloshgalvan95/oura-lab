"""Policy checks over a synthesized template, as plain functions.

The positive tests run them on the real stack. The planted tests break a copy of
the template and expect the same function to fail, so a check that never fails
cannot pass unnoticed.
"""

from __future__ import annotations

import json
from typing import Any

Doc = dict[str, Any]


def resources_of(doc: Doc, resource_type: str) -> dict[str, Doc]:
    """Return the resources of one type by logical id."""
    return {
        logical_id: resource
        for logical_id, resource in doc["Resources"].items()
        if resource["Type"] == resource_type
    }


def one(doc: Doc, resource_type: str) -> Doc:
    """Return the properties of the only resource of a type."""
    found = resources_of(doc, resource_type)
    assert len(found) == 1, f"expected one {resource_type}, found {len(found)}"
    return next(iter(found.values()))["Properties"]


def role_id(doc: Doc, role_name: str) -> str:
    """Return the logical id of the role with this physical name."""
    for logical_id, resource in resources_of(doc, "AWS::IAM::Role").items():
        if resource["Properties"].get("RoleName") == role_name:
            return logical_id
    raise AssertionError(f"no role named {role_name}")


def role_statements(doc: Doc, role_name: str) -> list[Doc]:
    """Return every policy statement attached to a role, with actions as lists."""
    target = role_id(doc, role_name)
    statements: list[Doc] = []
    for policy in resources_of(doc, "AWS::IAM::Policy").values():
        attached = [item.get("Ref") for item in policy["Properties"]["Roles"]]
        if target not in attached:
            continue
        for statement in policy["Properties"]["PolicyDocument"]["Statement"]:
            actions = statement["Action"]
            statements.append(
                {**statement, "Action": [actions] if isinstance(actions, str) else actions}
            )
    return statements


def actions_of(statements: list[Doc]) -> set[str]:
    """Return the union of the actions of some statements."""
    return {action for statement in statements for action in statement["Action"]}


def text(value: object) -> str:
    """Return a stable text form of a resolved template value."""
    return json.dumps(value, sort_keys=True)


def assert_bucket_private(doc: Doc) -> None:
    """The data bucket blocks public access, encrypts by default, and versions."""
    bucket = one(doc, "AWS::S3::Bucket")
    block = bucket["PublicAccessBlockConfiguration"]
    for setting in (
        "BlockPublicAcls",
        "BlockPublicPolicy",
        "IgnorePublicAcls",
        "RestrictPublicBuckets",
    ):
        assert block.get(setting) is True, f"{setting} is not true"
    rules = bucket["BucketEncryption"]["ServerSideEncryptionConfiguration"]
    assert rules[0]["ServerSideEncryptionByDefault"]["SSEAlgorithm"] == "AES256"
    assert bucket["VersioningConfiguration"]["Status"] == "Enabled"


def assert_api_read_has_no_secret_access(doc: Doc) -> None:
    """The read Lambda has no Secrets Manager, SSM, KMS, or Cognito permission."""
    for statement in role_statements(doc, _api_read_name(doc)):
        for action in statement["Action"]:
            prefix = action.split(":", 1)[0]
            assert prefix not in {"secretsmanager", "ssm", "kms", "cognito-idp"}, action


def assert_no_wildcard_resources(doc: Doc) -> None:
    """No allow statement uses ``*`` as the resource or as the action."""
    policies = [
        *(
            p["Properties"]["PolicyDocument"]
            for p in resources_of(doc, "AWS::IAM::Policy").values()
        ),
        *(
            p["Properties"]["PolicyDocument"]
            for p in resources_of(doc, "AWS::IAM::ManagedPolicy").values()
        ),
    ]
    for document in policies:
        for statement in document["Statement"]:
            resources = statement["Resource"]
            listed = [resources] if isinstance(resources, (str, dict)) else resources
            assert "*" not in listed, f"wildcard resource in {text(statement)}"
            actions = statement["Action"]
            assert "*" not in ([actions] if isinstance(actions, str) else actions)


def _api_read_name(doc: Doc) -> str:
    for resource in resources_of(doc, "AWS::IAM::Role").values():
        name = resource["Properties"].get("RoleName", "")
        if name.endswith("-api-read"):
            return str(name)
    raise AssertionError("no api-read role")
