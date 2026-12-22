from typing import Annotated

from dishka import AsyncContainer
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, ToolAnnotations
from pydantic import Field, ValidationError

from apps.mcp.auth import require_authenticated_actor
from apps.mcp.tools.common import (
    error_tool_result,
    ok_tool_result,
    validation_error_result,
)
from modules.mcp.dtos.tool_dtos import McpAddCommentInputDTO
from modules.mcp.use_cases.tool_use_cases import McpAddCommentUseCase, McpToolError

_CREATE_COMMENT_ANNOTATIONS = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=False,
    open_world_hint=False,
)


def register_comment_tools(server: MCPServer, container: AsyncContainer) -> None:
    """Register task comment MCP tools."""

    @server.tool(
        name="add_comment",
        title="Thêm bình luận công việc",
        description=(
            "Thêm một bình luận mới vào công việc trên Meetly theo task_id, "
            "tự động gửi thông báo đến người được nhắc tên (mentions) và người thực hiện công việc."
        ),
        annotations=_CREATE_COMMENT_ANNOTATIONS,
    )
    async def add_comment(
        task_id: Annotated[
            str,
            Field(description="Mã định danh task cần bình luận (ULID)."),
        ],
        content: Annotated[
            str,
            Field(
                description="Nội dung bình luận rõ ràng, ngắn gọn (plain text, tối đa 5000 ký tự)."
            ),
        ],
        mentions: Annotated[
            list[str] | None,
            Field(
                description=(
                    "Danh sách user_id của người được nhắc tên (lấy trường user_id từ list_workspace_members, "
                    "KHÔNG dùng member_id)."
                )
            ),
        ] = None,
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
