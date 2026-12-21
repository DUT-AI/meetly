from abc import ABC, abstractmethod
from datetime import datetime

from modules.mcp.domain.entities import McpAccessTokenEntity, McpAuditEntryEntity
from modules.mcp.domain.enums import McpAuditStatus


class IMcpTokenRepository(ABC):
    """Repository interface for MCP personal access tokens."""

    @abstractmethod
    async def create(
        self,
        user_id: str,
        name: str,
        token_prefix: str,
        token_hash: str,
        expires_at: datetime | None = None,
    ) -> McpAccessTokenEntity:
        """Persist a new hashed MCP access token."""

    @abstractmethod
    async def get_by_hash(self, token_hash: str) -> McpAccessTokenEntity | None:
        """Look up a token by its SHA-256 hex digest."""

    @abstractmethod
    async def list_by_user(self, user_id: str) -> list[McpAccessTokenEntity]:
        """List all tokens belonging to a user, newest first."""

    @abstractmethod
    async def get_by_id_for_user(
        self, token_id: str, user_id: str
    ) -> McpAccessTokenEntity | None:
        """Fetch a single token owned by user_id."""

    @abstractmethod
    async def revoke(
        self, token_id: str, user_id: str, revoked_at: datetime
    ) -> McpAccessTokenEntity | None:
        """Mark a token as revoked immediately."""

    @abstractmethod
    async def touch_last_used_at(self, token_id: str, used_at: datetime) -> None:
        """Update last_used_at timestamp for an active token."""


class IMcpAuditRepository(ABC):
    """Repository interface for MCP write audit logs."""

    @abstractmethod
    async def create(
        self,
        user_id: str,
        token_id: str | None,
        tool_name: str,
        status: McpAuditStatus,
        workspace_id: str | None = None,
        project_id: str | None = None,
        task_id: str | None = None,
        error_code: str | None = None,
    ) -> McpAuditEntryEntity:
        """Record an MCP tool execution audit entry."""
