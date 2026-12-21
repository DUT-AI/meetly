from datetime import datetime

from sqlalchemy import desc, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from modules.mcp.domain.entities import McpAccessTokenEntity
from modules.mcp.domain.interfaces import IMcpTokenRepository
from modules.mcp.models.access_token import McpAccessTokenModel


class SqlMcpTokenRepository(IMcpTokenRepository):
    """Async SQLAlchemy repository for MCP access tokens."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        user_id: str,
        name: str,
        token_prefix: str,
        token_hash: str,
        expires_at: datetime | None = None,
    ) -> McpAccessTokenEntity:
        model = McpAccessTokenModel(
            user_id=user_id,
            name=name,
            token_prefix=token_prefix,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self.session.add(model)
        await self.session.flush()
        await self.session.refresh(model)
        return model.to_entity()

    async def get_by_hash(self, token_hash: str) -> McpAccessTokenEntity | None:
        stmt = select(McpAccessTokenModel).where(
            McpAccessTokenModel.token_hash == token_hash
        )
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        return model.to_entity() if model else None

    async def list_by_user(self, user_id: str) -> list[McpAccessTokenEntity]:
        stmt = (
            select(McpAccessTokenModel)
            .where(McpAccessTokenModel.user_id == user_id)
            .order_by(desc(McpAccessTokenModel.created_at))
        )
        result = await self.session.execute(stmt)
        return [m.to_entity() for m in result.scalars().all()]

    async def get_by_id_for_user(
        self, token_id: str, user_id: str
    ) -> McpAccessTokenEntity | None:
        stmt = select(McpAccessTokenModel).where(
            McpAccessTokenModel.id == token_id,
            McpAccessTokenModel.user_id == user_id,
        )
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        return model.to_entity() if model else None

    async def revoke(
        self, token_id: str, user_id: str, revoked_at: datetime
    ) -> McpAccessTokenEntity | None:
        stmt = select(McpAccessTokenModel).where(
            McpAccessTokenModel.id == token_id,
            McpAccessTokenModel.user_id == user_id,
        )
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        if not model:
            return None
        if model.revoked_at is None:
            model.revoked_at = revoked_at
            await self.session.flush()
            await self.session.refresh(model)
        return model.to_entity()

    async def touch_last_used_at(self, token_id: str, used_at: datetime) -> None:
        stmt = (
            update(McpAccessTokenModel)
            .where(McpAccessTokenModel.id == token_id)
            .values(last_used_at=used_at)
        )
        await self.session.execute(stmt)
        await self.session.flush()
