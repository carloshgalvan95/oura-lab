"""Interfaces the handlers depend on.

Adapters for AWS live behind these ports and are not part of this package
yet. ``memory`` holds the in-memory implementations used by tests.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Protocol

from oura_lab.auth import TokenSet
from oura_lab.backend.identity import Sub

SyncState = Literal["ok", "idle", "error"]


class OuraOAuthError(Exception):
    """Raised when the Oura token endpoint rejects an exchange."""


@dataclass(frozen=True)
class UserRecord:
    """The profile item of one user.

    Attributes:
        needs_reauth: The refresh token is lost, so the user must reconnect.
        sync_state: Outcome of the last sync run.
        stale: The latest snapshot is older than expected.
        disconnected: The user disconnected, so sync skips them.
    """

    needs_reauth: bool = False
    sync_state: SyncState = "idle"
    stale: bool = False
    disconnected: bool = False


@dataclass(frozen=True)
class ConsentRecord:
    """The consent item of one user."""

    text_version: str
    scopes: tuple[str, ...]
    accepted_at: int


@dataclass(frozen=True)
class OAuthState:
    """A pending Oura authorization, bound to one user."""

    state: str = field(repr=False)
    sub: Sub
    code_verifier: str = field(repr=False)
    expires_at: int


@dataclass(frozen=True)
class OuraAppCredentials:
    """The Oura client id and secret. The secret is omitted from ``repr``."""

    client_id: str
    client_secret: str = field(repr=False)


class Clock(Protocol):
    """Source of the current Unix time."""

    def now(self) -> float:
        """Return seconds since the epoch."""
        ...


class RandomSource(Protocol):
    """Source of URL-safe random tokens."""

    def token(self, nbytes: int) -> str:
        """Return a URL-safe token built from ``nbytes`` random bytes."""
        ...


class SnapshotStore(Protocol):
    """Per-user objects: the snapshot and the warehouse file."""

    def read_latest(self, sub: Sub) -> dict[str, object] | None:
        """Return the latest snapshot, or None when there is none."""
        ...

    def write_latest(self, sub: Sub, snapshot: Mapping[str, object]) -> None:
        """Replace the latest snapshot."""
        ...

    def download_warehouse(self, sub: Sub, destination: Path) -> bool:
        """Copy the warehouse to ``destination``. Return False when none exists."""
        ...

    def upload_warehouse(self, sub: Sub, source: Path) -> None:
        """Replace the warehouse with the file at ``source``."""
        ...

    def delete_all(self, sub: Sub) -> int:
        """Delete every object and every version under the user prefix.

        Returns:
            The number of deleted objects and versions. Zero when nothing exists.
        """
        ...


class UserTable(Protocol):
    """User, consent, lease, and OAuth state items."""

    def get_user(self, sub: Sub) -> UserRecord | None:
        """Return the profile, or None for a user the table does not know."""
        ...

    def mark_connected(self, sub: Sub) -> None:
        """Create the profile when needed, clear disconnected and needs_reauth."""
        ...

    def mark_disconnected(self, sub: Sub) -> None:
        """Set disconnected on an existing profile. Does nothing without one."""
        ...

    def mark_needs_reauth(self, sub: Sub) -> None:
        """Set needs_reauth on an existing profile. Does nothing without one."""
        ...

    def record_sync(self, sub: Sub, sync_state: SyncState, stale: bool) -> None:
        """Store a sync outcome on an existing profile. Does nothing without one."""
        ...

    def get_consent(self, sub: Sub) -> ConsentRecord | None:
        """Return the stored consent, or None."""
        ...

    def put_consent(self, sub: Sub, record: ConsentRecord) -> None:
        """Store the consent record, replacing any earlier one."""
        ...

    def acquire_lease(self, sub: Sub, owner: str, now: float, ttl_seconds: int) -> bool:
        """Take the sync lease when it is free or expired. Return whether it was taken."""
        ...

    def release_lease(self, sub: Sub, owner: str) -> None:
        """Release the lease when ``owner`` holds it."""
        ...

    def put_oauth_state(self, record: OAuthState) -> None:
        """Store a pending authorization."""
        ...

    def consume_oauth_state(self, state: str, now: float) -> OAuthState | None:
        """Return and delete a pending authorization.

        The item is deleted even when it has expired, so a state works once.

        Returns:
            The record, or None when it is unknown, used, or expired.
        """
        ...

    def delete_user_items(self, sub: Sub) -> None:
        """Delete every item stored for the user. Does nothing when there are none."""
        ...


class TokenVault(Protocol):
    """The user's Oura token pair. The storage service stays behind this port."""

    def read(self, sub: Sub) -> TokenSet | None:
        """Return the stored pair, or None."""
        ...

    def write(self, sub: Sub, tokens: TokenSet) -> None:
        """Replace the stored pair."""
        ...

    def delete(self, sub: Sub) -> None:
        """Delete the pair with no recovery window. Does nothing when absent."""
        ...


class AppCredentials(Protocol):
    """The Oura app client id and secret."""

    def read(self) -> OuraAppCredentials:
        """Return the app credentials."""
        ...


class OuraOAuth(Protocol):
    """The Oura authorization server."""

    def authorize_url(self, *, client_id: str, state: str, code_challenge: str) -> str:
        """Return the URL the user opens to authorize, with an S256 challenge."""
        ...

    def exchange_code(
        self, credentials: OuraAppCredentials, *, code: str, code_verifier: str
    ) -> TokenSet:
        """Exchange an authorization code for a token pair.

        Raises:
            OuraOAuthError: When the server rejects the exchange.
        """
        ...

    def revoke(self, tokens: TokenSet) -> None:
        """Revoke a token pair at Oura. A no-op until the endpoint is verified."""
        ...


class AccountDirectory(Protocol):
    """The identity provider's user accounts."""

    def delete_user(self, sub: Sub) -> None:
        """Delete the account. Does nothing when it is already gone."""
        ...


class SnapshotBuilder(Protocol):
    """Builds the snapshot document after a sync."""

    def build(self, sub: Sub, warehouse: Path) -> dict[str, object]:
        """Return a v1 snapshot for the user."""
        ...
