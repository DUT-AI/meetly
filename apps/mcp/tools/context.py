from dishka import AsyncContainer
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult
from pydantic import ValidationError

from apps.mcp.auth import require_authenticated_actor
from apps.mcp.tools.common import (
    error_tool_result,
    ok_tool_result,
    validation_error_result,
)
from modules.mcp.dtos.tool_dtos import (
    McpListMembersInputDTO,
    McpListProjectsInputDTO,
)
from modules.mcp.use_cases.tool_use_cases import McpContextUseCases, McpToolError


def register_context_tools(server: MCPServer, container: AsyncContainer) -> None:
    """Register read-only Workspace / Project / Member discovery tools."""

    @server.tool(
        name="list_workspaces",
        description=(
            "Liệt kê toàn bộ Workspace mà người dùng hiện tại đang tham gia trên Meetly "
            "(trả về id, tên và vai trò). Luôn gọi công cụ này đầu tiên nếu chưa biết workspace_id."
        ),
    )
    async def list_workspaces() -> CallToolResult:
        user_id, _ = require_authenticated_actor()
        async with container() as request_container:
            uc = await request_container.get(McpContextUseCases)
            try:
                return ok_tool_result(await uc.list_workspaces(user_id=user_id))
            except McpToolError as exc:
                return error_tool_result(exc.error)

    @server.tool(
        name="list_projects",
        description=(
            "Liệt kê các Project thuộc một Workspace cụ thể mà người dùng có quyền truy cập. "
            "Dùng để ánh xạ tên dự án trong hội thoại sang project_id chính xác."
        ),
    )
    async def list_projects(workspace_id: str) -> CallToolResult:
        user_id, _ = require_authenticated_actor()
        try:
            payload = McpListProjectsInputDTO(workspace_id=workspace_id)
        except ValidationError as exc:
            return validation_error_result(exc)

        async with container() as request_container:
            uc = await request_container.get(McpContextUseCases)
            try:
                return ok_tool_result(
                    await uc.list_projects(user_id=user_id, payload=payload)
                )
            except McpToolError as exc:
                return error_tool_result(exc.error)

    @server.tool(
        name="list_workspace_members",
        description=(
            "Liệt kê danh sách thành viên trong một Workspace (member_id, user_id, name, email, role), "
            "hỗ trợ lọc theo từ khóa search. Dùng để lấy member_id hợp lệ trước khi gán assignee_ids."
        ),
    )
    async def list_workspace_members(
        workspace_id: str,
        search: str | None = None,
    ) -> CallToolResult:
        user_id, _ = require_authenticated_actor()
        try:
            payload = McpListMembersInputDTO(workspace_id=workspace_id, search=search)
        except ValidationError as exc:
            return validation_error_result(exc)

        async with container() as request_container:
            uc = await request_container.get(McpContextUseCases)
            try:
                return ok_tool_result(
                    await uc.list_workspace_members(user_id=user_id, payload=payload)
                )
            except McpToolError as exc:
                return error_tool_result(exc.error)
