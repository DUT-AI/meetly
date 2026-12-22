import base64
import hashlib
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse

import pytest

from modules.mcp.domain.entities import McpAccessTokenEntity
from modules.mcp.domain.interfaces import IMcpTokenRepository
from modules.mcp.dtos.oauth_dtos import OAuthClientRegistrationRequestDTO
from modules.mcp.services.oauth_service import (
    McpOAuthError,
    McpOAuthService,
    is_allowed_redirect_uri,
)


class _InMemoryTokenRepo(IMcpTokenRepository):
    def __init__(self) -> None:
        self.tokens: dict[str, McpAccessTokenEntity] = {}
        self._seq = 0

    async def create(
        self,
        user_id: str,
        name: str,
        token_prefix: str,
        token_hash: str,
        expires_at: datetime | None = None,
    ) -> McpAccessTokenEntity:
        self._seq += 1
        now = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
        entity = McpAccessTokenEntity(
            id=f"tok_{self._seq}",
            user_id=user_id,
            name=name,
            token_prefix=token_prefix,
            token_hash=token_hash,
            expires_at=expires_at,
            revoked_at=None,
            last_used_at=None,
            created_at=now,
            updated_at=now,
        )
        self.tokens[entity.id] = entity
        return entity

    async def get_by_hash(self, token_hash: str) -> McpAccessTokenEntity | None:
        for item in self.tokens.values():
            if item.token_hash == token_hash:
                return item
        return None

    async def list_by_user(self, user_id: str) -> list[McpAccessTokenEntity]:
        return [t for t in self.tokens.values() if t.user_id == user_id]

    async def get_by_id_for_user(
        self, token_id: str, user_id: str
    ) -> McpAccessTokenEntity | None:
        t = self.tokens.get(token_id)
        return t if t and t.user_id == user_id else None

    async def revoke(
        self, token_id: str, user_id: str, revoked_at: datetime
    ) -> McpAccessTokenEntity | None:
        t = self.tokens.get(token_id)
        if not t or t.user_id != user_id:
            return None
        t.revoked_at = revoked_at
        return t

    async def touch_last_used_at(self, token_id: str, used_at: datetime) -> None:
        if token_id in self.tokens:
            self.tokens[token_id].last_used_at = used_at


class _DisabledRedis:
    async def set(self, *args, **kwargs):
        raise RuntimeError("redis disabled in unit test")

    async def get(self, *args, **kwargs):
        raise RuntimeError("redis disabled in unit test")

    async def delete(self, *args, **kwargs):
        raise RuntimeError("redis disabled in unit test")


def _make_pkce_pair(verifier: str) -> tuple[str, str]:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def test_redirect_uri_validation():
    assert is_allowed_redirect_uri(
        "https://oauth-redirect.googleusercontent.com/r/user_bound_custom-mcp-6d6bdc351214fb6510e4330e"
    )
    assert is_allowed_redirect_uri("http://localhost:6274/oauth/callback")
    assert not is_allowed_redirect_uri("http://evil.example.com/callback")
    assert not is_allowed_redirect_uri("javascript:alert(1)")


@pytest.mark.asyncio
async def test_oauth_dcr_pkce_and_refresh_flow():
    service = McpOAuthService(redis_client=_DisabledRedis())  # type: ignore[arg-type]
    repo = _InMemoryTokenRepo()

    redirect_uri = "https://oauth-redirect.googleusercontent.com/r/user_bound_custom-mcp-6d6bdc351214fb6510e4330e"
    registered = await service.register_client(
        OAuthClientRegistrationRequestDTO(
            client_name="Gemini Custom MCP",
            redirect_uris=[redirect_uri],
            token_endpoint_auth_method="none",
        )
    )
    assert registered.client_id.startswith("mtly_client_")
    assert registered.client_secret is None

    verifier, challenge = _make_pkce_pair("test_pkce_verifier_1234567890_abcdef")
    redirect_url = await service.create_authorization_code(
        user_id="42",
        client_id=registered.client_id,
        redirect_uri=redirect_uri,
        code_challenge=challenge,
        code_challenge_method="S256",
        state="xyz-state",
        scope="mcp:tools",
    )

    qs = parse_qs(urlparse(redirect_url).query)
    assert qs["state"] == ["xyz-state"]
    code = qs["code"][0]

    # Wrong verifier must fail (and consumes one-time code)
    with pytest.raises(McpOAuthError) as exc_info:
        await service.exchange_authorization_code(
            code=code,
            client_id=registered.client_id,
            redirect_uri=redirect_uri,
            code_verifier="wrong_verifier",
            client_secret=None,
            token_repo=repo,
        )
    assert exc_info.value.error == "invalid_grant"

    # Issue a fresh code and exchange with valid verifier
    redirect_url2 = await service.create_authorization_code(
        user_id="42",
        client_id=registered.client_id,
        redirect_uri=redirect_uri,
        code_challenge=challenge,
        code_challenge_method="S256",
        state=None,
        scope="mcp:tools",
    )
    code2 = parse_qs(urlparse(redirect_url2).query)["code"][0]

    token_resp = await service.exchange_authorization_code(
        code=code2,
        client_id=registered.client_id,
        redirect_uri=redirect_uri,
        code_verifier=verifier,
        client_secret=None,
        token_repo=repo,
    )
    assert token_resp.access_token.startswith("mtly_mcp_")
    assert token_resp.refresh_token is not None
    assert len(repo.tokens) == 1
    first_token = next(iter(repo.tokens.values()))
    assert first_token.name == "OAuth: Gemini Custom MCP"

    # Refresh token rotation revokes old token and issues a fresh one
    refreshed = await service.exchange_refresh_token(
        refresh_token=token_resp.refresh_token,
        client_id=registered.client_id,
        client_secret=None,
        token_repo=repo,
    )
    assert refreshed.access_token.startswith("mtly_mcp_")
    assert refreshed.access_token != token_resp.access_token
    assert first_token.revoked_at is not None
    assert len(repo.tokens) == 2
