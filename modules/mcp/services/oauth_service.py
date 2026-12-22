import base64
import hashlib
import json
import os
import secrets
import time
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from loguru import logger
from redis.asyncio import Redis

from core.config.redis import redis_settings
from modules.mcp.domain.interfaces import IMcpTokenRepository
from modules.mcp.dtos.oauth_dtos import (
    OAuthClientInfoDTO,
    OAuthClientRegistrationRequestDTO,
    OAuthClientRegistrationResponseDTO,
    OAuthTokenResponseDTO,
)
from modules.mcp.services.token_crypto import generate_mcp_token

OAUTH_CLIENT_TTL_SECONDS = 365 * 24 * 60 * 60
OAUTH_CODE_TTL_SECONDS = 300
OAUTH_TOKEN_TTL_DAYS = 90
OAUTH_TOKEN_TTL_SECONDS = OAUTH_TOKEN_TTL_DAYS * 24 * 60 * 60


class McpOAuthError(Exception):
    """Structured OAuth 2.1 error response."""

    def __init__(
        self,
        error: str,
        error_description: str,
        status_code: int = 400,
    ) -> None:
        super().__init__(error_description)
        self.error = error
        self.error_description = error_description
        self.status_code = status_code


def is_allowed_redirect_uri(uri: str) -> bool:
    """Allow any valid HTTPS redirect URI plus localhost/127.0.0.1 for local dev."""
    try:
        parsed = urlparse(uri)
    except Exception:
        return False

    if not parsed.scheme or not parsed.netloc:
        return False
    if parsed.fragment:
        return False
    if parsed.scheme == "https":
        return True
    return parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1"}


def verify_pkce_s256(code_verifier: str, code_challenge: str) -> bool:
    """Verify PKCE S256 code_verifier against code_challenge."""
    if not code_verifier or not code_challenge:
        return False
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    computed = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return secrets.compare_digest(computed, code_challenge)


def append_query_params(url: str, params: dict[str, str]) -> str:
    """Safely append query parameters to a redirect_uri."""
    parsed = urlparse(url)
    existing = dict(parse_qsl(parsed.query, keep_blank_values=True))
    existing.update(params)
    return urlunparse(parsed._replace(query=urlencode(existing)))


class McpOAuthService:
    """OAuth 2.1 Authorization Server service for Meetly Remote MCP.

    Supports:
    - RFC 7591 Dynamic Client Registration + optional static client from env vars
    - Authorization Code + PKCE (S256)
    - Reusing Meetly's `mcp_tokens` table so OAuth tokens appear and can be revoked in `/settings/mcp`
    - Refresh Token rotation via Redis (with in-memory fallback for unit tests)
    """

    def __init__(self, redis_client: Redis | None = None) -> None:
        self._redis = redis_client
        self._memory_store: dict[str, tuple[float, dict[str, Any]]] = {}

    def _get_client(self) -> Redis:
        if self._redis is None:
            self._redis = Redis.from_url(redis_settings.url, decode_responses=True)
        return self._redis

    async def _store_json(self, key: str, payload: dict[str, Any], ttl: int) -> None:
        try:
            await self._get_client().set(key, json.dumps(payload), ex=ttl)
            return
        except Exception as exc:
            logger.warning(f"[MCP OAuth] Redis set failed, using memory fallback: {exc}")
        self._memory_store[key] = (time.time() + ttl, payload)

    async def _get_json(self, key: str) -> dict[str, Any] | None:
        try:
            raw = await self._get_client().get(key)
            if raw:
                return json.loads(raw)
        except Exception as exc:
            logger.warning(f"[MCP OAuth] Redis get failed, using memory fallback: {exc}")
        entry = self._memory_store.get(key)
        if not entry:
            return None
        expires_at, payload = entry
        if time.time() > expires_at:
            self._memory_store.pop(key, None)
            return None
        return payload

    async def _pop_json(self, key: str) -> dict[str, Any] | None:
        try:
            client = self._get_client()
            raw = await client.get(key)
            if raw:
                await client.delete(key)
                return json.loads(raw)
        except Exception as exc:
            logger.warning(f"[MCP OAuth] Redis pop failed, using memory fallback: {exc}")
        entry = self._memory_store.pop(key, None)
        if not entry:
            return None
        expires_at, payload = entry
        if time.time() > expires_at:
            return None
        return payload

    def _get_static_client(self, client_id: str) -> dict[str, Any] | None:
        static_id = os.getenv("MCP_OAUTH_CLIENT_ID", "").strip()
        if not static_id or not secrets.compare_digest(static_id, client_id):
            return None
        static_secret = os.getenv("MCP_OAUTH_CLIENT_SECRET", "").strip() or None
        static_name = os.getenv("MCP_OAUTH_CLIENT_NAME", "Meetly MCP Client").strip()
        return {
            "client_id": static_id,
            "client_secret": static_secret,
            "client_name": static_name or "Meetly MCP Client",
            "redirect_uris": [],
            "token_endpoint_auth_method": (
                "client_secret_post" if static_secret else "none"
            ),
            "is_static": True,
        }

    async def register_client(
        self, payload: OAuthClientRegistrationRequestDTO
    ) -> OAuthClientRegistrationResponseDTO:
        for uri in payload.redirect_uris:
            if not is_allowed_redirect_uri(uri):
                raise McpOAuthError(
                    "invalid_redirect_uri",
                    f"Redirect URI không hợp lệ (chỉ chấp nhận HTTPS hoặc localhost): {uri}",
                )

        auth_method = payload.token_endpoint_auth_method or "none"
        client_id = f"mtly_client_{secrets.token_urlsafe(16)}"
        client_secret = (
            None if auth_method == "none" else f"mtly_secret_{secrets.token_urlsafe(24)}"
        )
        issued_at = int(time.time())

        client_name = payload.client_name.strip() or "MCP AI Client"
        redirect_uris = list(payload.redirect_uris)
        grant_types = list(payload.grant_types)
        response_types = list(payload.response_types)

        record: dict[str, Any] = {
            "client_id": client_id,
            "client_secret": client_secret,
            "client_name": client_name,
            "redirect_uris": redirect_uris,
            "grant_types": grant_types,
            "response_types": response_types,
            "token_endpoint_auth_method": auth_method,
            "client_id_issued_at": issued_at,
        }
        await self._store_json(
            f"mcp:oauth:client:{client_id}", record, OAUTH_CLIENT_TTL_SECONDS
        )

        return OAuthClientRegistrationResponseDTO(
            client_id=client_id,
            client_secret=client_secret,
            client_name=client_name,
            redirect_uris=redirect_uris,
            grant_types=grant_types,
            response_types=response_types,
            token_endpoint_auth_method=auth_method,
            client_id_issued_at=issued_at,
        )

    async def resolve_client(
        self, client_id: str, redirect_uri: str, scope: str = "mcp:tools"
    ) -> OAuthClientInfoDTO:
        if not is_allowed_redirect_uri(redirect_uri):
            raise McpOAuthError(
                "invalid_redirect_uri",
                "Redirect URI không hợp lệ (chỉ hỗ trợ HTTPS hoặc localhost).",
            )

        client = self._get_static_client(client_id) or await self._get_json(
            f"mcp:oauth:client:{client_id}"
        )
        if not client:
            raise McpOAuthError(
                "invalid_client",
                "OAuth client chưa được đăng ký hoặc đã hết hạn.",
            )

        registered_uris: list[str] = client.get("redirect_uris") or []
        if registered_uris and redirect_uri not in registered_uris:
            raise McpOAuthError(
                "invalid_redirect_uri",
                "redirect_uri không khớp với danh sách đã đăng ký của client.",
            )

        return OAuthClientInfoDTO(
            client_id=client_id,
            client_name=str(client.get("client_name") or "MCP AI Client"),
            redirect_uri=redirect_uri,
            scope=scope or "mcp:tools",
        )

    async def create_authorization_code(
        self,
        *,
        user_id: str,
        client_id: str,
        redirect_uri: str,
        code_challenge: str,
        code_challenge_method: str,
        state: str | None,
        scope: str,
    ) -> str:
        if code_challenge_method.upper() != "S256" or not code_challenge.strip():
            raise McpOAuthError(
                "invalid_request",
                "OAuth 2.1 yêu cầu PKCE với code_challenge_method=S256.",
            )

        client_info = await self.resolve_client(client_id, redirect_uri, scope)
        code = secrets.token_urlsafe(32)
        await self._store_json(
            f"mcp:oauth:code:{code}",
            {
                "user_id": user_id,
                "client_id": client_info.client_id,
                "client_name": client_info.client_name,
                "redirect_uri": client_info.redirect_uri,
                "code_challenge": code_challenge.strip(),
                "scope": client_info.scope,
            },
            OAUTH_CODE_TTL_SECONDS,
        )

        params: dict[str, str] = {"code": code}
        if state:
            params["state"] = state
        return append_query_params(client_info.redirect_uri, params)

    async def _verify_client_secret(
        self, client_id: str, client_secret: str | None
    ) -> dict[str, Any]:
        client = self._get_static_client(client_id) or await self._get_json(
            f"mcp:oauth:client:{client_id}"
        )
        if not client:
            raise McpOAuthError(
                "invalid_client",
                "OAuth client không hợp lệ.",
                status_code=401,
            )
        expected_secret = client.get("client_secret")
        if expected_secret and (
            not client_secret or not secrets.compare_digest(expected_secret, client_secret)
        ):
            raise McpOAuthError(
                "invalid_client",
                "client_secret không chính xác.",
                status_code=401,
            )
        return client

    async def exchange_authorization_code(
        self,
        *,
        code: str,
        client_id: str,
        redirect_uri: str,
        code_verifier: str,
        client_secret: str | None,
        token_repo: IMcpTokenRepository,
    ) -> OAuthTokenResponseDTO:
        await self._verify_client_secret(client_id, client_secret)

        record = await self._pop_json(f"mcp:oauth:code:{code}")
        if not record:
            raise McpOAuthError(
                "invalid_grant",
                "Mã xác thực (authorization code) không hợp lệ hoặc đã hết hạn.",
            )

        if record.get("client_id") != client_id:
            raise McpOAuthError("invalid_grant", "client_id không khớp với mã xác thực.")
        if record.get("redirect_uri") != redirect_uri:
            raise McpOAuthError(
                "invalid_grant", "redirect_uri không khớp với mã xác thực."
            )
        if not verify_pkce_s256(code_verifier, str(record.get("code_challenge") or "")):
            raise McpOAuthError("invalid_grant", "PKCE code_verifier không hợp lệ.")

        return await self._issue_tokens(
            user_id=str(record["user_id"]),
            client_id=client_id,
            client_name=str(record.get("client_name") or "MCP AI Client"),
            scope=str(record.get("scope") or "mcp:tools"),
            token_repo=token_repo,
        )

    async def exchange_refresh_token(
        self,
        *,
        refresh_token: str,
        client_id: str,
        client_secret: str | None,
        token_repo: IMcpTokenRepository,
    ) -> OAuthTokenResponseDTO:
        await self._verify_client_secret(client_id, client_secret)

        record = await self._pop_json(f"mcp:oauth:refresh:{refresh_token}")
        if not record or record.get("client_id") != client_id:
            raise McpOAuthError(
                "invalid_grant",
                "Refresh token không hợp lệ hoặc đã hết hạn.",
            )

        old_token_id = record.get("token_id")
        user_id = str(record["user_id"])
        if old_token_id:
            try:
                await token_repo.revoke(
                    token_id=str(old_token_id),
                    user_id=user_id,
                    revoked_at=datetime.now(UTC),
                )
            except Exception as exc:
                logger.warning(f"[MCP OAuth] Failed to revoke rotated token: {exc}")

        return await self._issue_tokens(
            user_id=user_id,
            client_id=client_id,
            client_name=str(record.get("client_name") or "MCP AI Client"),
            scope=str(record.get("scope") or "mcp:tools"),
            token_repo=token_repo,
        )

    async def _issue_tokens(
        self,
        *,
        user_id: str,
        client_id: str,
        client_name: str,
        scope: str,
        token_repo: IMcpTokenRepository,
    ) -> OAuthTokenResponseDTO:
        raw_token, token_prefix, token_hash = generate_mcp_token()
        expires_at = datetime.now(UTC) + timedelta(days=OAUTH_TOKEN_TTL_DAYS)
        token_label = f"OAuth: {client_name}"[:100]

        entity = await token_repo.create(
            user_id=user_id,
            name=token_label,
            token_prefix=token_prefix,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        refresh_token = f"mtly_rt_{secrets.token_urlsafe(32)}"
        await self._store_json(
            f"mcp:oauth:refresh:{refresh_token}",
            {
                "user_id": user_id,
                "client_id": client_id,
                "client_name": client_name,
                "token_id": entity.id,
                "scope": scope,
            },
            OAUTH_TOKEN_TTL_SECONDS,
        )

        return OAuthTokenResponseDTO(
            access_token=raw_token,
            token_type="Bearer",
            expires_in=OAUTH_TOKEN_TTL_SECONDS,
            refresh_token=refresh_token,
            scope=scope,
        )
