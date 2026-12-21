from dataclasses import dataclass
from datetime import UTC, datetime

from modules.mcp.domain.enums import McpAuditStatus, McpTokenStatus


@dataclass
class McpAccessTokenEntity:
    """Domain entity for a user-scoped MCP personal access token."""

    id: str
    user_id: str
    name: str
    token_prefix: str
    token_hash: str
    expires_at: datetime | None
    last_used_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @property
    def status(self) -> McpTokenStatus:
        if self.revoked_at is not None:
            return McpTokenStatus.REVOKED
        if self.expires_at is not None:
            expires_utc = (
                self.expires_at.replace(tzinfo=UTC)
                if self.expires_at.tzinfo is None
                else self.expires_at
            )
            if expires_utc <= datetime.now(UTC):
                return McpTokenStatus.EXPIRED
        return McpTokenStatus.ACTIVE


@dataclass
class McpAuditEntryEntity:
    """Domain entity for an MCP write-operation audit log entry."""

    id: str
    user_id: str
    token_id: str | None
    tool_name: str
    workspace_id: str | None
    project_id: str | None
    task_id: str | None
    status: McpAuditStatus
    error_code: str | None
    created_at: datetime
