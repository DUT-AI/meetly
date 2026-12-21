from datetime import datetime

from sqlalchemy import DateTime, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from core.database.base import Base, TimestampMixin, ULIDPrimaryKeyMixin
from modules.mcp.domain.entities import McpAccessTokenEntity


class McpAccessTokenModel(Base, ULIDPrimaryKeyMixin, TimestampMixin):
    """Persistent user-scoped MCP personal access token (stores SHA-256 hash only)."""

    __tablename__ = "mcp_access_tokens"
    __table_args__ = (
        Index("ux_mcp_access_tokens_token_hash", "token_hash", unique=True),
        Index("ix_mcp_access_tokens_user_id_created_at", "user_id", "created_at"),
    )

    user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    token_prefix: Mapped[str] = mapped_column(String(20), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    def to_entity(self) -> McpAccessTokenEntity:
        return McpAccessTokenEntity(
            id=self.id,
            user_id=self.user_id,
            name=self.name,
            token_prefix=self.token_prefix,
            token_hash=self.token_hash,
            expires_at=self.expires_at,
            last_used_at=self.last_used_at,
            revoked_at=self.revoked_at,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )
