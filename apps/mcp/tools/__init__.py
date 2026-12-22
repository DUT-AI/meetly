from dishka import AsyncContainer
from mcp.server.mcpserver import MCPServer

from apps.mcp.tools.comments import register_comment_tools
from apps.mcp.tools.context import register_context_tools
from apps.mcp.tools.tasks import register_task_tools


def register_tools(server: MCPServer, container: AsyncContainer) -> None:
    """Register all Meetly MCP tools grouped by domain."""
    register_context_tools(server, container)
    register_task_tools(server, container)
    register_comment_tools(server, container)
