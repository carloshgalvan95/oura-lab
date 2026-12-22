"""Shared botocore clients for adapter tests. They never reach the network."""

from __future__ import annotations

import functools

import boto3
from types_boto3_cognito_idp import CognitoIdentityProviderClient
from types_boto3_dynamodb import DynamoDBClient
from types_boto3_s3 import S3Client
from types_boto3_secretsmanager import SecretsManagerClient

REGION = "us-east-1"


@functools.cache
def s3() -> S3Client:
    """Return one S3 client for the whole test run. A stubber intercepts every call."""
    return boto3.client("s3", region_name=REGION)


@functools.cache
def dynamodb() -> DynamoDBClient:
    """Return one DynamoDB client for the whole test run."""
    return boto3.client("dynamodb", region_name=REGION)


@functools.cache
def secretsmanager() -> SecretsManagerClient:
    """Return one Secrets Manager client for the whole test run."""
    return boto3.client("secretsmanager", region_name=REGION)


@functools.cache
def cognito() -> CognitoIdentityProviderClient:
    """Return one Cognito client for the whole test run."""
    return boto3.client("cognito-idp", region_name=REGION)
