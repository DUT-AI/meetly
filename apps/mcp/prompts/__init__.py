from mcp.server.mcpserver import MCPServer

from apps.mcp.prompts.workflows import register_workflow_prompts


def register_prompts(server: MCPServer) -> None:
    """Register all Meetly MCP prompts."""
    register_workflow_prompts(server)
