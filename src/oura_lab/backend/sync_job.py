"""The sync Lambda: one user per invocation, under a lease.

The job reuses ``run_sync`` and the single-use refresh logic in ``auth``. The
token pair lives behind the ``TokenVault`` port, and a refreshed pair is
written there before the new access token is used.
"""

from __future__ import annotations

import json
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from oura_lab import __version__
from oura_lab.auth import AuthError, TokenSet
from oura_lab.backend.consent import current_consent
from oura_lab.backend.identity import Event, Sub, as_mapping, parse_sub
from oura_lab.backend.logs import LogConfig, RunLog
from oura_lab.backend.ports import (
    AppCredentials,
    Clock,
    RandomSource,
    SnapshotBuilder,
    SnapshotStore,
    TokenVault,
    UserTable,
)
from oura_lab.config import DEFAULT_OVERLAP_DAYS, DEFAULT_TIMEZONE, Settings
from oura_lab.http import Transport
from oura_lab.sync import SyncMode, run_sync

SyncResult = dict[str, str]

_MODES: dict[str, SyncMode] = {"incremental": "incremental", "backfill": "backfill"}


@dataclass(frozen=True)
class SyncDeps:
    """Everything the sync job may touch.

    Attributes:
        transport: HTTP transport for the Oura API. None uses urllib.
        sleep: Retry sleep. None uses ``time.sleep``.
        scratch_root: Parent of the temporary directory. None uses the system default.
    """

    snapshots: SnapshotStore
    table: UserTable
    vault: TokenVault
    credentials: AppCredentials
    builder: SnapshotBuilder
    clock: Clock
    random: RandomSource
    consent_text_version: str
    lease_ttl_seconds: int
    log: LogConfig
    transport: Transport | None = None
    sleep: Callable[[float], None] | None = None
    scratch_root: Path | None = None


class VaultTokenStore:
    """A token store backed by the vault, for one user."""

    def __init__(self, vault: TokenVault, sub: Sub) -> None:
        self._vault = vault
        self._sub = sub

    def load(self) -> TokenSet:
        """Return the stored pair.

        Raises:
            AuthError: When the user has no stored pair.
        """
        tokens = self._vault.read(self._sub)
        if tokens is None:
            raise AuthError("no tokens are stored for this user")
        return tokens

    def save(self, tokens: TokenSet) -> None:
        """Replace the stored pair."""
        self._vault.write(self._sub, tokens)


class FixtureSnapshotBuilder:
    """Returns one committed synthetic snapshot for every user.

    This is the opt-in builder for tests of the deployed wiring. The real
    builder is ``WarehouseSnapshotBuilder``.
    """

    def __init__(self, path: Path) -> None:
        self._path = path

    def build(self, sub: Sub, warehouse: Path) -> dict[str, object]:
        """Return the fixture. The user and the warehouse are not read."""
        parsed: object = json.loads(self._path.read_text(encoding="utf-8"))
        document = as_mapping(parsed)
        if document is None:
            raise ValueError("snapshot fixture is not a JSON object")
        return dict(document)


def handler(event: Event, deps: SyncDeps) -> SyncResult:
    """Sync one user.

    Args:
        event: The scheduler payload, ``{"sub": "<user>"}`` with an optional
            ``"mode"`` of ``"incremental"`` or ``"backfill"``. It comes from a
            trusted internal source and is checked with the same shape rule.
            Without a mode, a user with no stored warehouse gets a backfill and
            any other user an incremental run.
        deps: The ports and settings.

    Returns:
        ``{"status": ...}`` with one of ``ok``, ``lease_busy``, ``needs_reauth``,
        ``invalid_input``, or ``skipped_*``.

    Raises:
        Exception: Any unexpected failure, after the user is marked in error
            and the lease is released, so the invocation counts as an error.
    """
    run = RunLog(
        deps.log,
        event="sync",
        route="sync",
        request_id=deps.random.token(9),
        started=deps.clock.now(),
    )
    sub = parse_sub(event.get("sub"))
    if sub is None:
        run.finish("invalid_input", deps.clock.now())
        return {"status": "invalid_input"}
    raw_mode = event.get("mode")
    mode: SyncMode | None = None
    if raw_mode is not None:
        if not isinstance(raw_mode, str) or raw_mode not in _MODES:
            run.finish("invalid_input", deps.clock.now())
            return {"status": "invalid_input"}
        mode = _MODES[raw_mode]
    run.set_user(sub)
    owner = deps.random.token(12)
    if not deps.table.acquire_lease(sub, owner, deps.clock.now(), deps.lease_ttl_seconds):
        run.finish("lease_busy", deps.clock.now())
        return {"status": "lease_busy"}
    try:
        status = _sync_user(sub, deps, mode)
    except Exception as exc:
        deps.table.record_sync(sub, "error", True)
        run.finish("error", deps.clock.now(), type(exc).__name__)
        raise
    else:
        run.finish(status, deps.clock.now())
        return {"status": status}
    finally:
        deps.table.release_lease(sub, owner)


def _skip_reason(sub: Sub, deps: SyncDeps) -> str | None:
    user = deps.table.get_user(sub)
    if user is None:
        return "skipped_unknown_user"
    if user.disconnected:
        return "skipped_disconnected"
    if current_consent(deps.table, sub, deps.consent_text_version) is None:
        return "skipped_no_consent"
    if user.needs_reauth:
        return "skipped_needs_reauth"
    return None


def _sync_user(sub: Sub, deps: SyncDeps, requested_mode: SyncMode | None) -> str:
    skipped = _skip_reason(sub, deps)
    if skipped is not None:
        return skipped
    app = deps.credentials.read()
    with tempfile.TemporaryDirectory(dir=deps.scratch_root) as scratch:
        settings = Settings(
            client_id=app.client_id,
            client_secret=app.client_secret,
            data_dir=Path(scratch) / "data",
            timezone=ZoneInfo(DEFAULT_TIMEZONE),
            overlap_days=DEFAULT_OVERLAP_DAYS,
            user_agent=f"oura-lab/{__version__}",
            include_personal_info=False,
        )
        deps.snapshots.download_warehouse(sub, settings.database_path)
        mode: SyncMode = requested_mode or (
            "incremental" if settings.database_path.is_file() else "backfill"
        )
        try:
            run_sync(
                settings,
                mode=mode,
                transport=deps.transport,
                sleep=deps.sleep,
                clock=deps.clock.now,
                token_store=VaultTokenStore(deps.vault, sub),
            )
        except AuthError:
            # A lost refresh response leaves the single-use token spent.
            deps.table.mark_needs_reauth(sub)
            deps.table.record_sync(sub, "error", True)
            return "needs_reauth"
        deps.snapshots.upload_warehouse(sub, settings.database_path)
        deps.snapshots.write_latest(sub, deps.builder.build(sub, settings.database_path))
    deps.table.record_sync(sub, "ok", False)
    return "ok"
