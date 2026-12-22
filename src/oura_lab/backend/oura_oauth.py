"""The Oura authorization server: authorize URL, PKCE, and the code exchange."""

from __future__ import annotations

import base64
import hashlib
import urllib.parse
from dataclasses import dataclass

from oura_lab.auth import AuthError, TokenSet, tokens_from_response
from oura_lab.backend.ports import Clock, OuraAppCredentials, OuraOAuthError
from oura_lab.config import TOKEN_URL
from oura_lab.http import HttpClient, RetryError

AUTHORIZE_URL = "https://cloud.ouraring.com/oauth/authorize"


@dataclass(frozen=True)
class OuraOAuthConfig:
    """Endpoints, the registered callback, and the scopes to request."""

    redirect_uri: str
    scopes: tuple[str, ...]
    authorize_url: str = AUTHORIZE_URL
    token_url: str = TOKEN_URL


def pkce_challenge(verifier: str) -> str:
    """Return the ``S256`` code challenge of ``verifier``.

    Args:
        verifier: The PKCE code verifier.

    Returns:
        The unpadded URL-safe base64 of the SHA-256 digest.
    """
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def build_authorize_url(
    config: OuraOAuthConfig, *, client_id: str, state: str, code_challenge: str
) -> str:
    """Return the Oura authorize URL for one pending authorization.

    Args:
        config: Endpoints and scopes.
        client_id: The Oura app client id.
        state: The random state bound to the user.
        code_challenge: The S256 challenge of the stored verifier.

    Returns:
        The full URL, with ``code_challenge_method`` set to ``S256``.
    """
    query = urllib.parse.urlencode(
        {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": config.redirect_uri,
            "scope": " ".join(config.scopes),
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
    )
    return f"{config.authorize_url}?{query}"


class HttpOuraOAuth:
    """``OuraOAuth`` over the retrying HTTP client."""

    def __init__(self, config: OuraOAuthConfig, http: HttpClient, clock: Clock) -> None:
        self._config = config
        self._http = http
        self._clock = clock

    def authorize_url(self, *, client_id: str, state: str, code_challenge: str) -> str:
        """Return the URL the user opens to authorize."""
        return build_authorize_url(
            self._config, client_id=client_id, state=state, code_challenge=code_challenge
        )

    def exchange_code(
        self, credentials: OuraAppCredentials, *, code: str, code_verifier: str
    ) -> TokenSet:
        """Exchange an authorization code for a token pair.

        Raises:
            OuraOAuthError: When the request fails or the response is not a token pair.
                The message never includes the code, the verifier, or the response.
        """
        form = urllib.parse.urlencode(
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self._config.redirect_uri,
                "client_id": credentials.client_id,
                "client_secret": credentials.client_secret,
                "code_verifier": code_verifier,
            }
        )
        try:
            result = self._http.request(
                "POST",
                self._config.token_url,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                body=form.encode("utf-8"),
            )
            return tokens_from_response(result, int(self._clock.now()))
        except (AuthError, RetryError):
            raise OuraOAuthError("the code exchange was rejected") from None

    def revoke(self, tokens: TokenSet) -> None:
        """Do nothing: an Oura revoke endpoint is not verified (ADR 0013)."""
