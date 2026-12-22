"""boto3 adapters for the backend ports, and the Lambda entrypoints.

This is the only package under ``oura_lab.backend`` that imports an AWS
client. Every adapter takes its client in the constructor, so tests use a
botocore stubber and no credential. See ``docs/backend.md``.
"""
