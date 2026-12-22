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
from apps.mcp.routes import register_routes
from apps.mcp.tools import register_tools
from core.config.notification import notification_settings

MCP_SERVER_NAME = "meetly-mcp-server"
MCP_SERVER_VERSION = "2.0.0"
MCP_SERVER_INSTRUCTIONS = (
    "Meetly Remote MCP Server cho phép tra cứu Workspace, Project, thành viên, "
    "tìm kiếm/xem chi tiết công việc, tạo mới (đơn lẻ hoặc hàng loạt), cập nhật task "
    "và thêm bình luận. Luôn gọi list_workspaces trước nếu chưa có workspace_id."
)


def _configured_base_url() -> str:
    configured = (notification_settings.app_url or "").strip().rstrip("/")
    return configured or "https://meetly.dutai.io.vn"


def build_mcp_server(
    container: AsyncContainer,
    token_verifier: TokenVerifier | None = None,
    public_base_url: str | None = None,
) -> MCPServer:
    """Create and wire the official mcp 2.x MCPServer with routes and tools."""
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
