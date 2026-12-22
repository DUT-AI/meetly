import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from dishka import AsyncContainer
from loguru import logger
from mcp.server.auth.provider import TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import AnyHttpUrl
from starlette.applications import Starlette

from apps.mcp.auth import MeetlyTokenVerifier
from apps.mcp.di import create_mcp_container
from apps.mcp.prompts import register_prompts
from apps.mcp.routes import register_routes
from apps.mcp.tools import register_tools
from core.config.notification import notification_settings

MCP_SERVER_NAME = "meetly-mcp-server"
MCP_SERVER_VERSION = "2.0.0"
MCP_SERVER_INSTRUCTIONS = """
Meetly Remote MCP Server giúp quản lý công việc (Workspace, Project, Task, Comment) trên Meetly.

Quy trình làm việc chuẩn:
1. Luôn gọi `list_workspaces` trước nếu chưa có `workspace_id`, sau đó gọi `list_projects` để lấy `project_id` chính xác.
2. Khi cần giao việc hoặc nhắc tên ai đó, gọi `list_workspace_members` (có thể truyền `search`) để đối chiếu đúng thành viên.
3. Trước khi tạo task mới, gọi `search_tasks` trên Project tương ứng để kiểm tra tránh tạo trùng.
4. Khi cần xem chi tiết mô tả/nhãn/ngày bắt đầu của một task, gọi `get_task`.

Quy tắc tham số quan trọng:
- Phân biệt rõ ID: `assignee_ids` (trong `create_task`, `create_tasks_batch`, `update_task`) và `assignee_id` (trong `search_tasks`) BẮT BUỘC dùng `member_id`. Ngược lại, `mentions` (trong `add_comment`) BẮT BUỘC dùng `user_id`.
- Ngày giờ (`due_date`): luôn dùng định dạng ISO-8601 kèm múi giờ Việt Nam `+07:00` (VD: `2026-12-26T17:00:00+07:00`). Không tự bịa hạn chót nếu người dùng không nêu.
- Chống tạo trùng: luôn truyền `idempotency_key` ổn định khi tạo task từ biên bản họp hoặc khi có khả năng gọi lại.
- Xác nhận trước khi ghi lớn: trình bày danh sách tóm tắt cho người dùng duyệt trước khi gọi `create_tasks_batch` hoặc lưu trữ task (`archived=true`).
- Luôn kèm link `url` của task trong câu trả lời sau khi tạo, cập nhật hoặc bình luận.
""".strip()


def _configured_base_url() -> str:
    configured = (notification_settings.app_url or "").strip().rstrip("/")
    return configured or "https://meetly.dutai.io.vn"


def build_mcp_server(
    container: AsyncContainer,
    token_verifier: TokenVerifier | None = None,
    public_base_url: str | None = None,
) -> MCPServer:
    """Create and wire the official mcp 2.x MCPServer with routes, tools, and prompts."""
    base_url = (public_base_url or _configured_base_url()).rstrip("/")
    verifier = token_verifier or MeetlyTokenVerifier(container)

    server = MCPServer(
        name=MCP_SERVER_NAME,
        version=MCP_SERVER_VERSION,
        instructions=MCP_SERVER_INSTRUCTIONS,
        token_verifier=verifier,
        auth=AuthSettings(
            issuer_url=AnyHttpUrl(base_url),
            resource_server_url=AnyHttpUrl(f"{base_url}/mcp"),
            scopes_supported=["mcp:tools"],
            required_scopes=["mcp:tools"],
            validate_token_resource=False,
        ),
    )

    register_routes(server, container=container, version=MCP_SERVER_VERSION)
    register_tools(server, container=container)
    register_prompts(server)
    return server


def build_mcp_app(
    container: AsyncContainer | None = None,
    token_verifier: TokenVerifier | None = None,
    public_base_url: str | None = None,
) -> Starlette:
    """Build the stateless Streamable HTTP Starlette ASGI app for Meetly MCP."""
    owned_container = container is None
    active_container = container or create_mcp_container()
    server = build_mcp_server(
        container=active_container,
        token_verifier=token_verifier,
        public_base_url=public_base_url,
    )

    starlette_app = server.streamable_http_app(
        streamable_http_path="/mcp",
        json_response=True,
        stateless_http=True,
        host="0.0.0.0",
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False
        ),
    )

    original_lifespan = starlette_app.router.lifespan_context

    @asynccontextmanager
    async def _managed_lifespan(app_instance: Starlette) -> AsyncIterator[None]:
        logger.info(
            f"[Meetly MCP] Starting standalone MCP server (version={MCP_SERVER_VERSION}, stateless=True)"
        )
        async with original_lifespan(app_instance):
            try:
                yield
            finally:
                if owned_container:
                    await active_container.close()
                    from core.database.session import engine

                    await engine.dispose()
                    logger.info("[Meetly MCP] Dishka container and DB engine disposed.")

    starlette_app.router.lifespan_context = _managed_lifespan
    return starlette_app


app = build_mcp_app()


if __name__ == "__main__":
    port = int(os.getenv("MCP_PORT", "8002"))
    uvicorn.run(
        "apps.mcp.main:app",
        host="0.0.0.0",
        port=port,
        reload=True,
    )
