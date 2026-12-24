from __future__ import annotations

from typing import Any, Sequence, cast

import httpx

from waysdrop._address import check_address
from waysdrop._answer import read_answer, time_limit
from waysdrop._secret import Secret, check_header_token
from waysdrop.oauth.authorize import build_authorize_url
from waysdrop.oauth.errors import OAuthError, infer_oauth_issuer, validate_client_id
from waysdrop.oauth.types import DiscoveryDocument, PkcePair, TokenResponse, UserInfo

DEFAULT_SCOPES = ("openid", "profile", "email")


class OAuthClient:
    def __init__(
        self,
        client_id: str,
        redirect_uri: str,
        *,
        client_secret: str | None = None,
        issuer: str | None = None,
        timeout: float = 30.0,
        client: httpx.Client | None = None,
    ) -> None:
        validate_client_id(client_id)
        # Empty or left out: a public app, which has no secret.
        if client_secret:
            check_header_token(client_secret, "client_secret")
        self._client_id = client_id
        # Wrapped, so printing or dumping the client never shows the secret.
        self._client_secret = Secret(client_secret) if client_secret else None
        self._redirect_uri = redirect_uri
        self._issuer = check_address(issuer or infer_oauth_issuer(client_id), "issuer")
        self._timeout = timeout
        self._client = client or httpx.Client(timeout=timeout)
        self._discovery: DiscoveryDocument | None = None

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> OAuthClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def get_discovery(self) -> DiscoveryDocument:
        if self._discovery is None:
            document = self._request("GET", "/oauth/.well-known/openid-configuration")
            self._discovery = cast(DiscoveryDocument, document)
        return self._discovery

    def build_authorize_url(
        self,
        *,
        scope: str | Sequence[str] | None = None,
        state: str | None = None,
        pkce: PkcePair | None = None,
    ) -> str:
        return build_authorize_url(
            f"{self._issuer}/oauth/authorize",
            self._client_id,
            self._redirect_uri,
            scope=scope,
            state=state,
            pkce=pkce,
        )

    def exchange_code(self, code: str, *, code_verifier: str | None = None) -> TokenResponse:
        body: dict[str, str] = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self._redirect_uri,
            "client_id": self._client_id,
        }
        if self._client_secret:
            body["client_secret"] = self._client_secret.reveal()
        if code_verifier:
            body["code_verifier"] = code_verifier
        return self._token_request(body)

    def refresh_token(self, refresh_token: str) -> TokenResponse:
        body: dict[str, str] = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": self._client_id,
        }
        if self._client_secret:
            body["client_secret"] = self._client_secret.reveal()
        return self._token_request(body)

    def revoke_token(self, token: str) -> None:
        body: dict[str, str] = {
            "token": token,
            "client_id": self._client_id,
        }
        if self._client_secret:
            body["client_secret"] = self._client_secret.reveal()
        self._request("POST", "/oauth/revoke", json=body)

    def get_user_info(self, access_token: str) -> UserInfo:
        return cast(
            UserInfo,
            self._request(
                "GET",
                "/oauth/userinfo",
                headers={"Authorization": f"Bearer {check_header_token(access_token, 'access_token')}"},
            ),
        )

    def _token_request(self, body: dict[str, str]) -> TokenResponse:
        return cast(TokenResponse, self._request("POST", "/oauth/token", json=body))

    def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, object]:
        res = self._client.request(
            method,
            f"{self._issuer}{path}",
            json=json,
            headers={"Accept": "application/json", **(headers or {})},
            # Followed, a redirect would carry the secret or token to another address,
            # and another address must not say where people sign in.
            follow_redirects=False,
            timeout=cast(Any, time_limit(self._client, self._timeout)),
        )
        fault, payload = read_answer(res.status_code, res.content)
        if fault is not None:
            raise OAuthError(res.status_code, message=fault)
        if not res.is_success:
            body = cast("dict[str, Any]", payload)
            raise OAuthError(
                res.status_code,
                error=body.get("error"),
                error_description=body.get("error_description"),
                message=body.get("message"),
            )
        return cast("dict[str, object]", payload)
