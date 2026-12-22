from mcp.server.mcpserver import MCPServer
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


def register_health_routes(server: MCPServer, version: str) -> None:
    """Register liveness health check route for Docker and Traefik."""

    @server.custom_route("/health", methods=["GET"])
    async def health_check(_request: Request) -> Response:
        return JSONResponse(
            {
                "status": "ok",
                "service": "meetly-mcp",
                "version": version,
            }
        )
