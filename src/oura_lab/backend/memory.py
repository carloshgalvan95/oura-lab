"""In-memory implementations of the ports, for tests.

They hold plain Python values, touch no network, and use the same key
builders as the real adapters will.
"""

from __future__ import annotations

import base64
import dataclasses
import hashlib
import json
import urllib.parse
from collections.abc import Mapping
from pathlib import Path

from oura_lab.auth import TokenSet
from oura_lab.backend import keys
from oura_lab.backend.identity import Sub
from oura_lab.backend.oura_oauth import OuraOAuthConfig, build_authorize_url, pkce_challenge
from oura_lab.backend.ports import (
    ConsentRecord,
    OAuthState,
    OuraAppCredentials,
    OuraOAuthError,
    SyncState,
    UserRecord,
)


class FakeClock:
    """A clock that moves only when a test says so."""

    def __init__(self, start: float = 1_800_000_000.0) -> None:
        self._now = start

    def now(self) -> float:
        """Return the current fake time."""
        return self._now

    def advance(self, seconds: float) -> None:
        """Move the clock forward."""
        self._now += seconds


class DeterministicRandom:
    """Reproducible URL-safe tokens from a seed and a counter."""

    def __init__(self, seed: str = "seed") -> None:
        self._seed = seed
        self._counter = 0

    def token(self, nbytes: int) -> str:
        """Return a URL-safe token built from ``nbytes`` derived bytes (at most 64)."""
        if not 1 <= nbytes <= 64:
            raise ValueError("nbytes must be between 1 and 64")
        self._counter += 1
        digest = hashlib.sha512(f"{self._seed}:{self._counter}".encode()).digest()
        return base64.urlsafe_b64encode(digest[:nbytes]).rstrip(b"=").decode("ascii")


class MemorySnapshotStore:
    """Versioned objects under the same keys the S3 adapter will use."""

    def __init__(self) -> None:
        self._versions: dict[str, list[bytes]] = {}

    def read_latest(self, sub: Sub) -> dict[str, object] | None:
        """Return the latest snapshot, or None."""
        versions = self._versions.get(keys.snapshot_key(sub))
        if not versions:
            return None
        parsed: object = json.loads(versions[-1])
        if not isinstance(parsed, dict):
            raise ValueError("snapshot object is not a JSON object")
        return {str(key): value for key, value in parsed.items()}

    def write_latest(self, sub: Sub, snapshot: Mapping[str, object]) -> None:
        """Add a new version of the latest snapshot."""
        payload = json.dumps(snapshot, sort_keys=True).encode("utf-8")
        self._versions.setdefault(keys.snapshot_key(sub), []).append(payload)

    def download_warehouse(self, sub: Sub, destination: Path) -> bool:
        """Write the latest warehouse version to ``destination``."""
        versions = self._versions.get(keys.warehouse_key(sub))
        if not versions:
            return False
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(versions[-1])
        return True

    def upload_warehouse(self, sub: Sub, source: Path) -> None:
        """Add a new version of the warehouse."""
        self._versions.setdefault(keys.warehouse_key(sub), []).append(source.read_bytes())

    def delete_all(self, sub: Sub) -> int:
        """Remove every key and every version under the user prefix."""
        prefix = keys.user_prefix(sub)
        doomed = [name for name in self._versions if name.startswith(prefix)]
        count = sum(len(self._versions[name]) for name in doomed)
        for name in doomed:
            del self._versions[name]
        return count

    def put_object(self, key: str, payload: bytes) -> None:
        """Add a version under a raw key. Tests use it to seed other prefixes."""
        self._versions.setdefault(key, []).append(payload)

    def version_count(self, key: str) -> int:
        """Return how many versions a key holds."""
        return len(self._versions.get(key, []))

    def keys_under(self, prefix: str) -> list[str]:
        """Return the keys that start with ``prefix``."""
        return sorted(name for name in self._versions if name.startswith(prefix))

    def dump(self) -> dict[str, list[bytes]]:
        """Return a copy of every key and its versions."""
        return {name: list(versions) for name, versions in self._versions.items()}


@dataclasses.dataclass
class _Lease:
    owner: str
    expires_at: float


class MemoryUserTable:
    """One dictionary keyed by partition key and sort key, like the real table."""

    def __init__(self) -> None:
        self._items: dict[tuple[str, str], object] = {}

    def get_user(self, sub: Sub) -> UserRecord | None:
        """Return the profile, or None."""
        item = self._items.get((keys.user_pk(sub), keys.PROFILE_SK))
        return item if isinstance(item, UserRecord) else None

    def mark_connected(self, sub: Sub) -> None:
        """Create the profile and clear disconnected and needs_reauth."""
        current = self.get_user(sub) or UserRecord()
        self._put_user(sub, dataclasses.replace(current, disconnected=False, needs_reauth=False))

    def mark_disconnected(self, sub: Sub) -> None:
        """Set disconnected when a profile exists."""
        current = self.get_user(sub)
        if current is not None:
            self._put_user(sub, dataclasses.replace(current, disconnected=True))

    def mark_needs_reauth(self, sub: Sub) -> None:
        """Set needs_reauth when a profile exists."""
        current = self.get_user(sub)
        if current is not None:
            self._put_user(sub, dataclasses.replace(current, needs_reauth=True))

    def record_sync(self, sub: Sub, sync_state: SyncState, stale: bool) -> None:
        """Store a sync outcome when a profile exists."""
        current = self.get_user(sub)
        if current is not None:
            self._put_user(sub, dataclasses.replace(current, sync_state=sync_state, stale=stale))

    def get_consent(self, sub: Sub) -> ConsentRecord | None:
        """Return the stored consent, or None."""
        item = self._items.get((keys.user_pk(sub), keys.CONSENT_SK))
        return item if isinstance(item, ConsentRecord) else None

    def put_consent(self, sub: Sub, record: ConsentRecord) -> None:
        """Seed a consent record. No handler calls this: there is no consent endpoint."""
        self._items[(keys.user_pk(sub), keys.CONSENT_SK)] = record

    def put_user(self, sub: Sub, record: UserRecord) -> None:
        """Seed a profile."""
        self._put_user(sub, record)

    def acquire_lease(self, sub: Sub, owner: str, now: float, ttl_seconds: int) -> bool:
        """Take the lease when it is free or expired."""
        slot = (keys.user_pk(sub), keys.LEASE_SK)
        held = self._items.get(slot)
        if isinstance(held, _Lease) and held.expires_at > now:
            return False
        self._items[slot] = _Lease(owner=owner, expires_at=now + ttl_seconds)
        return True

    def release_lease(self, sub: Sub, owner: str) -> None:
        """Release the lease when ``owner`` holds it."""
        slot = (keys.user_pk(sub), keys.LEASE_SK)
        held = self._items.get(slot)
        if isinstance(held, _Lease) and held.owner == owner:
            del self._items[slot]

    def put_oauth_state(self, record: OAuthState) -> None:
        """Store a pending authorization."""
        self._items[(keys.oauth_state_pk(record.state), keys.OAUTH_STATE_SK)] = record

    def consume_oauth_state(self, state: str, now: float) -> OAuthState | None:
        """Return and delete a pending authorization when it is still valid."""
        if not keys.is_valid_state(state):
            return None
        item = self._items.pop((keys.oauth_state_pk(state), keys.OAUTH_STATE_SK), None)
        if isinstance(item, OAuthState) and item.expires_at > now:
            return item
        return None

    def delete_user_items(self, sub: Sub) -> None:
        """Delete every item whose partition key is the user's."""
        pk = keys.user_pk(sub)
        for slot in [slot for slot in self._items if slot[0] == pk]:
            del self._items[slot]

    def pending_states(self) -> list[OAuthState]:
        """Return the authorizations that have not been consumed."""
        return [item for item in self._items.values() if isinstance(item, OAuthState)]

    def items_of(self, sub: Sub) -> dict[str, object]:
        """Return the user's items by sort key."""
        pk = keys.user_pk(sub)
        return {slot[1]: item for slot, item in self._items.items() if slot[0] == pk}

    def _put_user(self, sub: Sub, record: UserRecord) -> None:
        self._items[(keys.user_pk(sub), keys.PROFILE_SK)] = record


class MemoryTokenVault:
    """Token pairs held in a dictionary."""

    def __init__(self) -> None:
        self._tokens: dict[Sub, TokenSet] = {}
        self.writes: list[Sub] = []

    def read(self, sub: Sub) -> TokenSet | None:
        """Return the stored pair, or None."""
        return self._tokens.get(sub)

    def write(self, sub: Sub, tokens: TokenSet) -> None:
        """Replace the stored pair and record the write."""
        self._tokens[sub] = tokens
        self.writes.append(sub)

    def delete(self, sub: Sub) -> None:
        """Delete the pair. Nothing is kept, so there is no recovery."""
        self._tokens.pop(sub, None)

    def subs(self) -> list[Sub]:
        """Return the users that hold a pair."""
        return sorted(self._tokens)


class MemoryAppCredentials:
    """Fixed synthetic app credentials."""

    def __init__(self, client_id: str = "synthetic-client-id", secret: str = "synthetic-secret"):
        self._credentials = OuraAppCredentials(client_id=client_id, client_secret=secret)

    def read(self) -> OuraAppCredentials:
        """Return the credentials."""
        return self._credentials


class MemoryAccountDirectory:
    """A set of account ids."""

    def __init__(self) -> None:
        self._accounts: set[Sub] = set()

    def add(self, sub: Sub) -> None:
        """Create an account."""
        self._accounts.add(sub)

    def exists(self, sub: Sub) -> bool:
        """Return whether the account exists."""
        return sub in self._accounts

    def delete_user(self, sub: Sub) -> None:
        """Delete the account when it exists."""
        self._accounts.discard(sub)


class FakeOuraOAuth:
    """A fake Oura authorization server with no network.

    ``approve`` plays the user's browser: it reads the state and the PKCE
    challenge from an authorize URL and issues a one-use code for them.
    """

    def __init__(self, clock: FakeClock, config: OuraOAuthConfig | None = None) -> None:
        self._clock = clock
        self._config = config or OuraOAuthConfig(
            redirect_uri="https://api.example.invalid/oauth/oura/callback",
            scopes=("daily", "heartrate"),
        )
        self._codes: dict[str, str] = {}
        self._issued = 0
        self.exchanges = 0
        self.revoked = 0

    def authorize_url(self, *, client_id: str, state: str, code_challenge: str) -> str:
        """Return the URL a real server would receive."""
        return build_authorize_url(
            self._config, client_id=client_id, state=state, code_challenge=code_challenge
        )

    def approve(self, authorize_url: str) -> str:
        """Issue a code for the challenge in ``authorize_url``."""
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(authorize_url).query)
        if query["code_challenge_method"] != ["S256"]:
            raise OuraOAuthError("only S256 is accepted")
        self._issued += 1
        code = f"synthetic-code-{self._issued}"
        self._codes[code] = query["code_challenge"][0]
        return code

    def exchange_code(
        self, credentials: OuraAppCredentials, *, code: str, code_verifier: str
    ) -> TokenSet:
        """Return a token pair when the code is known and the verifier matches."""
        self.exchanges += 1
        challenge = self._codes.pop(code, None)
        if challenge is None or pkce_challenge(code_verifier) != challenge:
            raise OuraOAuthError("the code exchange was rejected")
        return TokenSet(
            access_token=f"synthetic-access-{self.exchanges}",
            refresh_token=f"synthetic-refresh-{self.exchanges}",
            expires_at=int(self._clock.now()) + 3600,
        )

    def revoke(self, tokens: TokenSet) -> None:
        """Count the call."""
        self.revoked += 1
