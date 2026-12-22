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
from modules.mcp.dtos.tool_dtos import McpAddCommentInputDTO
from modules.mcp.use_cases.tool_use_cases import McpAddCommentUseCase, McpToolError


def register_comment_tools(server: MCPServer, container: AsyncContainer) -> None:
    """Register task comment MCP tools."""

    @server.tool(
        name="add_comment",
        description=(
            "Thêm một bình luận mới vào công việc trên Meetly theo task_id, "
            "tự động gửi thông báo đến người được nhắc tên (mentions) và người thực hiện công việc."
        ),
    )
    async def add_comment(
        task_id: str,
        content: str,
        mentions: list[str] | None = None,
    ) -> CallToolResult:
        user_id, token_id = require_authenticated_actor()
        try:
            payload = McpAddCommentInputDTO(
                task_id=task_id,
                content=content,
                mentions=mentions or [],
            )
        except ValidationError as exc:
            return validation_error_result(exc)

        async with container() as request_container:
            uc = await request_container.get(McpAddCommentUseCase)
            try:
                return ok_tool_result(
                    await uc.execute(
                        user_id=user_id,
                        token_id=token_id,
                        payload=payload,
                    )
                )
            except McpToolError as exc:
                return error_tool_result(exc.error)
