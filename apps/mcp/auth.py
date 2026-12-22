from datetime import UTC, datetime

from dishka import AsyncContainer
from loguru import logger
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken, TokenVerifier

from modules.mcp.domain.enums import McpTokenStatus
from modules.mcp.domain.interfaces import IMcpTokenRepository
from modules.mcp.services.guard_service import McpGuardService
from modules.mcp.services.token_crypto import hash_mcp_token, is_valid_mcp_token_format


class MeetlyTokenVerifier(TokenVerifier):
    """Verify Meetly MCP Bearer tokens (both OAuth 2.1 grants and Personal Access Tokens)."""

    def __init__(self, container: AsyncContainer) -> None:
        self._container = container

    async def verify_token(self, token: str) -> AccessToken | None:
        if not token or not is_valid_mcp_token_format(token):
            return None

        async with self._container() as request_container:
            token_repo = await request_container.get(IMcpTokenRepository)
            guard_service = await request_container.get(McpGuardService)

            token_entity = await token_repo.get_by_hash(hash_mcp_token(token))
            if not token_entity or token_entity.status != McpTokenStatus.ACTIVE:
                return None

            allowed = await guard_service.check_rate_limit(token_entity.id)
            if not allowed:
                logger.warning(
                    f"[MCP] Rate limit exceeded for token_id={token_entity.id}"
                )
                return None

            try:
                await token_repo.touch_last_used_at(token_entity.id, datetime.now(UTC))
            except Exception as exc:
                logger.warning(
                    f"[MCP] Failed to update token last_used_at (token_id={token_entity.id}): {exc}"
                )

            expires_at = (
                int(token_entity.expires_at.timestamp())
                if token_entity.expires_at is not None
                else None
            )
            return AccessToken(
                token=token,
                client_id=token_entity.id,
                scopes=["mcp:tools"],
                expires_at=expires_at,
                subject=token_entity.user_id,
                claims={
                    "user_id": token_entity.user_id,
                    "token_id": token_entity.id,
                },
            )


def require_authenticated_actor() -> tuple[str, str]:
    """Extract authenticated (user_id, token_id) from MCP SDK auth context."""
    access_token = get_access_token()
    if access_token is None:
        raise PermissionError("Thiếu thông tin xác thực Bearer token.")
    claims = access_token.claims or {}
    user_id = str(claims.get("user_id") or access_token.subject or "")
    token_id = str(claims.get("token_id") or access_token.client_id or "")
    if not user_id:
        raise PermissionError("Token không chứa định danh người dùng hợp lệ.")
    return user_id, token_id
