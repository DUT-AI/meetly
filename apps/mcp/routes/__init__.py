from dishka import AsyncContainer
from mcp.server.mcpserver import MCPServer

from apps.mcp.routes.health import register_health_routes
from apps.mcp.routes.oauth import register_oauth_routes


def register_routes(
    server: MCPServer,
    container: AsyncContainer,
    version: str,
) -> None:
    """Register all custom HTTP routes for the standalone MCP server."""
    register_health_routes(server, version=version)
    register_oauth_routes(server, container=container)
