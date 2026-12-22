"""One structured log line per request or run.

The line has fixed fields only. It never carries a token, a header, a code,
a verifier, a state value, a secret, a snapshot body, or a health value, and
it names the user only by a salted hash prefix.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from oura_lab.backend.identity import Event, Sub, as_mapping

LOG_FIELDS = ("event", "route", "status", "duration_ms", "request_id", "user", "error")
USER_REF_CHARS = 12

_REQUEST_ID = re.compile(r"[A-Za-z0-9._=-]{1,64}")
_logger = logging.getLogger("oura_lab.backend")


def _emit_default(line: str) -> None:
    _logger.info(line)


@dataclass(frozen=True)
class LogConfig:
    """Where lines go and the salt for user references.

    Attributes:
        salt: Secret-ish value mixed into the user reference. Omitted from ``repr``.
        emit: Receives one JSON line. Defaults to the ``oura_lab.backend`` logger.
    """

    salt: str = field(repr=False)
    emit: Callable[[str], None] = _emit_default


def user_ref(salt: str, sub: Sub) -> str:
    """Return a short non-reversible reference for ``sub``.

    Args:
        salt: The configured salt.
        sub: The user's subject.

    Returns:
        The first 12 hex characters of SHA-256 over the salt and the subject.
    """
    digest = hashlib.sha256(f"{salt}:{sub}".encode()).hexdigest()
    return digest[:USER_REF_CHARS]


def request_id_of(event: Event) -> str:
    """Return the API Gateway request id, or ``unknown`` when it is not plain."""
    context = as_mapping(event.get("requestContext"))
    value = None if context is None else context.get("requestId")
    if isinstance(value, str) and _REQUEST_ID.fullmatch(value) is not None:
        return value
    return "unknown"


class RunLog:
    """Collects the fields of one request or run and writes the line once."""

    def __init__(
        self, config: LogConfig, *, event: str, route: str, request_id: str, started: float
    ) -> None:
        self._config = config
        self._event = event
        self._route = route
        self._request_id = request_id
        self._started = started
        self._sub: Sub | None = None

    def set_user(self, sub: Sub) -> None:
        """Record who the line is about."""
        self._sub = sub

    def finish(self, status: int | str, now: float, error: str | None = None) -> None:
        """Write the line.

        Args:
            status: An HTTP status for a request, or an outcome word for a run.
            now: The current time, to compute the duration.
            error: The class name of an unexpected exception, never its message.
        """
        record: dict[str, object] = {
            "event": self._event,
            "route": self._route,
            "status": status,
            "duration_ms": max(0, round((now - self._started) * 1000)),
            "request_id": self._request_id,
            "user": None if self._sub is None else user_ref(self._config.salt, self._sub),
            "error": error,
        }
        self._config.emit(json.dumps(record, sort_keys=True))
