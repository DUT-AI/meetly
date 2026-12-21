from datetime import UTC, datetime, timedelta

from core.exceptions import NotFoundException
from modules.mcp.domain.entities import McpAccessTokenEntity
from modules.mcp.domain.interfaces import IMcpTokenRepository
from modules.mcp.dtos.token_dtos import (
    McpTokenCreatedResponseDTO,
    McpTokenCreateDTO,
    McpTokenListResponseDTO,
    McpTokenResponseDTO,
)
from modules.mcp.services.token_crypto import generate_mcp_token


def _to_response_dto(entity: McpAccessTokenEntity) -> McpTokenResponseDTO:
    return McpTokenResponseDTO(
        id=entity.id,
        name=entity.name,
        token_prefix=entity.token_prefix,
        status=entity.status,
        expires_at=entity.expires_at,
        last_used_at=entity.last_used_at,
        revoked_at=entity.revoked_at,
        created_at=entity.created_at,
    )


class CreateMcpTokenUseCase:
    """Create a user-scoped MCP personal access token (raw secret returned once)."""

    def __init__(self, token_repo: IMcpTokenRepository) -> None:
        self.token_repo = token_repo

    async def execute(
        self, user_id: str, payload: McpTokenCreateDTO
    ) -> McpTokenCreatedResponseDTO:
        raw_token, token_prefix, token_hash = generate_mcp_token()
        expires_at: datetime | None = None
        if payload.expires_in_days is not None:
            expires_at = datetime.now(UTC) + timedelta(days=payload.expires_in_days)

        entity = await self.token_repo.create(
            user_id=user_id,
            name=payload.name,
            token_prefix=token_prefix,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        return McpTokenCreatedResponseDTO(
            id=entity.id,
            name=entity.name,
            token_prefix=entity.token_prefix,
            status=entity.status,
            expires_at=entity.expires_at,
            last_used_at=entity.last_used_at,
            revoked_at=entity.revoked_at,
            created_at=entity.created_at,
            token=raw_token,
            mcp_endpoint_path="/mcp",
        )


class ListMcpTokensUseCase:
    """List all MCP personal access tokens owned by the current user."""

    def __init__(self, token_repo: IMcpTokenRepository) -> None:
        self.token_repo = token_repo

    async def execute(self, user_id: str) -> McpTokenListResponseDTO:
        entities = await self.token_repo.list_by_user(user_id)
        docs = [_to_response_dto(e) for e in entities]
        return McpTokenListResponseDTO(
            documents=docs,
            total=len(docs),
            mcp_endpoint_path="/mcp",
        )


class RevokeMcpTokenUseCase:
    """Immediately revoke an MCP personal access token owned by the current user."""

    def __init__(self, token_repo: IMcpTokenRepository) -> None:
        self.token_repo = token_repo

    async def execute(self, token_id: str, user_id: str) -> McpTokenResponseDTO:
        revoked = await self.token_repo.revoke(
            token_id=token_id,
            user_id=user_id,
            revoked_at=datetime.now(UTC),
        )
        if not revoked:
            raise NotFoundException("Không tìm thấy khóa truy cập MCP.")
        return _to_response_dto(revoked)
