"""Helpers to read the error code of a botocore client error."""

from __future__ import annotations

from botocore.exceptions import ClientError


def error_code(error: ClientError) -> str:
    """Return the service error code of ``error``, or an empty string."""
    code = error.response.get("Error", {}).get("Code")
    return code if isinstance(code, str) else ""
