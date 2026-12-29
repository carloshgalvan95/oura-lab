"""HTTP API payload format 2.0 responses and the shared request wrapper."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Literal

from oura_lab.backend.identity import Event, Unauthorized, as_mapping
from oura_lab.backend.logs import LogConfig, RunLog, request_id_of
from oura_lab.backend.ports import Clock

SCHEMA_VERSION = "1"
Response = dict[str, object]
RouteFn = Callable[[Event, RunLog], Response]
ErrorCode = Literal[
    "unauthorized",
    "no_consent",
    "not_found",
    "invalid_request",
    "consent_version_mismatch",
]

_BASE_HEADERS = {"cache-control": "no-store"}


def json_response(status: int, body: Mapping[str, object]) -> Response:
    """Return a JSON response."""
    return {
        "statusCode": status,
        "headers": {**_BASE_HEADERS, "content-type": "application/json"},
        "body": json.dumps(body),
        "isBase64Encoded": False,
    }


def error_response(status: int, code: ErrorCode) -> Response:
    """Return a contract error body with its status."""
    return json_response(status, {"schema_version": SCHEMA_VERSION, "error": code})


def ack_response() -> Response:
    """Return the contract acknowledgement."""
    return json_response(200, {"schema_version": SCHEMA_VERSION, "done": True})


def redirect_response(location: str) -> Response:
    """Return a 302 redirect with an empty body."""
    return {
        "statusCode": 302,
        "headers": {**_BASE_HEADERS, "location": location},
        "body": "",
        "isBase64Encoded": False,
    }


def bad_request_response() -> Response:
    """Return a 400 with no detail about what was wrong."""
    return {
        "statusCode": 400,
        "headers": {**_BASE_HEADERS, "content-type": "text/plain"},
        "body": "bad request",
        "isBase64Encoded": False,
    }


def query_param(event: Event, name: str) -> str | None:
    """Return one query string value, or None."""
    params = as_mapping(event.get("queryStringParameters"))
    value = None if params is None else params.get(name)
    return value if isinstance(value, str) else None


def path_param(event: Event, name: str) -> str | None:
    """Return one path parameter, or None."""
    params = as_mapping(event.get("pathParameters"))
    value = None if params is None else params.get(name)
    return value if isinstance(value, str) else None


def serve(
    event: Event,
    *,
    routes: Mapping[str, RouteFn],
    log: LogConfig,
    clock: Clock,
) -> Response:
    """Dispatch on the route key, map identity failures, and log once.

    An unknown route is a 404. An unexpected exception is logged by class name
    only and becomes a generic 500, so no message can leak into a response.

    Args:
        event: The Lambda event.
        routes: Route key to function.
        log: Log configuration.
        clock: Time source for the duration.

    Returns:
        The response.
    """
    route_key = event.get("routeKey")
    known = isinstance(route_key, str) and route_key in routes
    run = RunLog(
        log,
        event="request",
        route=route_key if isinstance(route_key, str) and known else "unknown",
        request_id=request_id_of(event),
        started=clock.now(),
    )
    error: str | None = None
    try:
        if isinstance(route_key, str) and known:
            response = routes[route_key](event, run)
        else:
            response = error_response(404, "not_found")
    except Unauthorized:
        response = error_response(401, "unauthorized")
    except Exception as exc:
        error = type(exc).__name__
        response = {
            "statusCode": 500,
            "headers": {**_BASE_HEADERS, "content-type": "application/json"},
            "body": json.dumps({"message": "Internal Server Error"}),
            "isBase64Encoded": False,
        }
    status = response["statusCode"]
    run.finish(status if isinstance(status, int) else 500, clock.now(), error)
    return response
