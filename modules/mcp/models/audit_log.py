from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from core.database.base import Base, ULIDPrimaryKeyMixin
from modules.mcp.domain.entities import McpAuditEntryEntity
from modules.mcp.domain.enums import McpAuditStatus


class McpAuditLogModel(Base, ULIDPrimaryKeyMixin):
    """Audit log recording every task-creation attempt made through the MCP server."""

    __tablename__ = "mcp_audit_logs"
    __table_args__ = (
        Index("ix_mcp_audit_logs_user_id_created_at", "user_id", "created_at"),
        Index("ix_mcp_audit_logs_task_id", "task_id"),
    )

    user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    token_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("mcp_access_tokens.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    tool_name: Mapped[str] = mapped_column(String(64), nullable=False)
    workspace_id: Mapped[str | None] = mapped_column(
        String(36), nullable=True, index=True
    )
    project_id: Mapped[str | None] = mapped_column(
        String(36), nullable=True, index=True
    )
    task_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
        index=True,
    )

    def to_entity(self) -> McpAuditEntryEntity:
        return McpAuditEntryEntity(
            id=self.id,
            user_id=self.user_id,
            token_id=self.token_id,
            tool_name=self.tool_name,
            workspace_id=self.workspace_id,
            project_id=self.project_id,
            task_id=self.task_id,
            status=McpAuditStatus(self.status),
            error_code=self.error_code,
            created_at=self.created_at,
        )
