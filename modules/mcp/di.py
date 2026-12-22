from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from modules.mcp.domain.interfaces import IMcpAuditRepository, IMcpTokenRepository
from modules.mcp.protocol.mcp_server import McpServerHandler
from modules.mcp.repository.audit_repository import SqlMcpAuditRepository
from modules.mcp.repository.token_repository import SqlMcpTokenRepository
from modules.mcp.services.guard_service import McpGuardService
from modules.mcp.services.oauth_service import McpOAuthService
from modules.mcp.use_cases.token_use_cases import (
    CreateMcpTokenUseCase,
    ListMcpTokensUseCase,
    RevokeMcpTokenUseCase,
)
from modules.mcp.use_cases.tool_use_cases import (
    McpAddCommentUseCase,
    McpContextUseCases,
    McpCreateTasksBatchUseCase,
    McpCreateTaskUseCase,
    McpGetTaskUseCase,
    McpSearchTasksUseCase,
    McpUpdateTaskUseCase,
)


class McpProvider(Provider):
    """Dishka DI provider for the Meetly Remote MCP module."""

    scope = Scope.REQUEST

    @provide(scope=Scope.APP)
    def get_guard_service(self) -> McpGuardService:
        return McpGuardService()

    @provide(scope=Scope.APP)
    def get_oauth_service(self) -> McpOAuthService:
        return McpOAuthService()

    @provide
    def get_token_repository(self, session: AsyncSession) -> IMcpTokenRepository:
        return SqlMcpTokenRepository(session)

    @provide
    def get_audit_repository(self, session: AsyncSession) -> IMcpAuditRepository:
        return SqlMcpAuditRepository(session)

    create_token_uc = provide(CreateMcpTokenUseCase)
    list_tokens_uc = provide(ListMcpTokensUseCase)
    revoke_token_uc = provide(RevokeMcpTokenUseCase)

    context_uc = provide(McpContextUseCases)
    search_tasks_uc = provide(McpSearchTasksUseCase)
    get_task_uc = provide(McpGetTaskUseCase)
    create_task_uc = provide(McpCreateTaskUseCase)
    create_tasks_batch_uc = provide(McpCreateTasksBatchUseCase)
    update_task_uc = provide(McpUpdateTaskUseCase)
    add_comment_uc = provide(McpAddCommentUseCase)

    mcp_server_handler = provide(McpServerHandler)
