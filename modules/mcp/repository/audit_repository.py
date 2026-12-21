from sqlalchemy.ext.asyncio import AsyncSession

from modules.mcp.domain.entities import McpAuditEntryEntity
from modules.mcp.domain.enums import McpAuditStatus
from modules.mcp.domain.interfaces import IMcpAuditRepository
from modules.mcp.models.audit_log import McpAuditLogModel


class SqlMcpAuditRepository(IMcpAuditRepository):
    """Async SQLAlchemy repository for MCP audit log entries."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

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
        model = McpAuditLogModel(
            user_id=user_id,
            token_id=token_id,
            tool_name=tool_name,
            workspace_id=workspace_id,
            project_id=project_id,
            task_id=task_id,
            status=status.value,
            error_code=error_code,
        )
        self.session.add(model)
        await self.session.flush()
        await self.session.refresh(model)
        return model.to_entity()
