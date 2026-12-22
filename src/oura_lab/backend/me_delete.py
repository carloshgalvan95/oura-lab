"""The me-delete Lambda: disconnect from Oura and delete the caller's data."""

from __future__ import annotations

from dataclasses import dataclass

from oura_lab.backend.identity import Event, Sub, sub_from_event
from oura_lab.backend.logs import LogConfig, RunLog
from oura_lab.backend.ports import (
    AccountDirectory,
    Clock,
    OuraOAuth,
    OuraOAuthError,
    SnapshotStore,
    TokenVault,
    UserTable,
)
from oura_lab.backend.responses import Response, ack_response, serve


@dataclass(frozen=True)
class MeDeleteDeps:
    """Everything me-delete may touch."""

    snapshots: SnapshotStore
    table: UserTable
    vault: TokenVault
    oura: OuraOAuth
    accounts: AccountDirectory
    clock: Clock
    log: LogConfig


def handler(event: Event, deps: MeDeleteDeps) -> Response:
    """Serve one API Gateway request.

    Args:
        event: HTTP API payload format 2.0 event.
        deps: The ports and settings.

    Returns:
        The HTTP API response.
    """
    routes = {
        "POST /v1/me/disconnect": lambda e, run: _disconnect(e, run, deps),
        "DELETE /v1/me/data": lambda e, run: _delete(e, run, deps),
    }
    return serve(event, routes=routes, log=deps.log, clock=deps.clock)


def _disconnect(event: Event, run: RunLog, deps: MeDeleteDeps) -> Response:
    sub = sub_from_event(event)
    run.set_user(sub)
    deps.table.mark_disconnected(sub)
    _drop_tokens(deps, sub)
    return ack_response()


def _delete(event: Event, run: RunLog, deps: MeDeleteDeps) -> Response:
    """Delete everything for the caller.

    Every step is idempotent and the account goes last, so a failure part way
    leaves a caller who can still sign in and repeat the request.
    """
    sub = sub_from_event(event)
    run.set_user(sub)
    deps.table.mark_disconnected(sub)
    _drop_tokens(deps, sub)
    deps.snapshots.delete_all(sub)
    deps.table.delete_user_items(sub)
    deps.accounts.delete_user(sub)
    return ack_response()


def _drop_tokens(deps: MeDeleteDeps, sub: Sub) -> None:
    tokens = deps.vault.read(sub)
    if tokens is not None:
        try:
            deps.oura.revoke(tokens)
        except OuraOAuthError:
            # A failed revoke must not keep the stored pair alive.
            pass
    deps.vault.delete(sub)
