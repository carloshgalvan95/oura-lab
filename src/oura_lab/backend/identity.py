"""Caller identity from the verified JWT ``sub`` claim.

This is the only place a handler learns who the caller is. A user id in the
path, the query string, or the body is never read.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import NewType

Event = Mapping[str, object]
Sub = NewType("Sub", str)

SUB_PATTERN = re.compile(r"[A-Za-z0-9-]{1,128}")


class Unauthorized(Exception):
    """Raised when the request carries no usable verified ``sub``."""


def parse_sub(value: object) -> Sub | None:
    """Return ``value`` as a ``Sub`` when it has the accepted shape.

    Args:
        value: A candidate subject, for example a JWT claim.

    Returns:
        The subject, or None when it is not a string of 1 to 128 ASCII letters,
        digits, and hyphens.
    """
    if not isinstance(value, str) or SUB_PATTERN.fullmatch(value) is None:
        return None
    return Sub(value)


def as_mapping(value: object) -> Mapping[str, object] | None:
    """Return ``value`` when it is a mapping, otherwise None.

    Args:
        value: Any decoded JSON value.

    Returns:
        The mapping, or None.
    """
    if isinstance(value, Mapping):
        return {str(key): item for key, item in value.items()}
    return None


def sub_from_event(event: Event) -> Sub:
    """Read the verified ``sub`` of an HTTP API payload format 2.0 event.

    Args:
        event: The Lambda event.

    Returns:
        The caller's subject.

    Raises:
        Unauthorized: When the claim is missing, empty, or malformed.
    """
    node: object = event
    for key in ("requestContext", "authorizer", "jwt", "claims", "sub"):
        mapping = as_mapping(node)
        if mapping is None or key not in mapping:
            raise Unauthorized("sub claim is missing")
        node = mapping[key]
    sub = parse_sub(node)
    if sub is None:
        raise Unauthorized("sub claim is malformed")
    return sub
