import base64
from typing import Any

from dishka import AsyncContainer
from mcp.server.mcpserver import MCPServer
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from core.config.notification import notification_settings
from modules.mcp.domain.interfaces import IMcpTokenRepository
from modules.mcp.dtos.oauth_dtos import OAuthClientRegistrationRequestDTO
from modules.mcp.services.oauth_service import McpOAuthError, McpOAuthService


def resolve_public_base_url(request: Request) -> str:
    """Resolve canonical public origin behind Cloudflare / Traefik reverse proxy."""
    configured = (notification_settings.app_url or "").strip().rstrip("/")
    forwarded_host = request.headers.get("x-forwarded-host") or request.headers.get(
        "host"
    )
    if forwarded_host:
        host = forwarded_host.split(",")[0].strip()
        if not host.startswith(("localhost", "127.0.0.1")):
            forwarded_proto = (
                (request.headers.get("x-forwarded-proto") or "")
                .split(",")[0]
                .strip()
                .lower()
            )
            cf_visitor = (request.headers.get("cf-visitor") or "").lower()
            if (
                forwarded_proto == "https"
                or '"https"' in cf_visitor
                or configured.startswith("https://")
            ):
                proto = "https"
            else:
                proto = forwarded_proto or "https"
            return f"{proto}://{host}".rstrip("/")
    if configured:
        return configured
    return str(request.base_url).rstrip("/")


def _oauth_error_response(exc: McpOAuthError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.error,
            "error_description": exc.error_description,
        },
    )


def _extract_basic_credentials(request: Request) -> tuple[str | None, str | None]:
    auth = request.headers.get("authorization") or ""
    if not auth.lower().startswith("basic "):
        return None, None
    try:
        decoded = base64.b64decode(auth[6:].strip()).decode("utf-8")
        client_id, _, client_secret = decoded.partition(":")
        return client_id or None, client_secret or None
    except Exception:
        return None, None


def register_oauth_routes(server: MCPServer, container: AsyncContainer) -> None:
    """Register OAuth 2.1 discovery (RFC 9728 / 8414), DCR (RFC 7591), and token routes."""

    @server.custom_route("/.well-known/oauth-protected-resource", methods=["GET"])
    async def oauth_protected_resource_root(request: Request) -> Response:
        origin = resolve_public_base_url(request)
        return JSONResponse(
            {
                "resource": f"{origin}/mcp",
                "authorization_servers": [origin],
                "bearer_methods_supported": ["header"],
                "scopes_supported": ["mcp:tools"],
            }
        )

    @server.custom_route("/.well-known/oauth-authorization-server", methods=["GET"])
    @server.custom_route("/.well-known/openid-configuration", methods=["GET"])
    async def oauth_authorization_server_metadata(request: Request) -> Response:
        origin = resolve_public_base_url(request)
        return JSONResponse(
            {
                "issuer": origin,
                "authorization_endpoint": f"{origin}/oauth/authorize",
                "token_endpoint": f"{origin}/oauth/token",
                "registration_endpoint": f"{origin}/oauth/register",
                "response_types_supported": ["code"],
                "grant_types_supported": ["authorization_code", "refresh_token"],
                "code_challenge_methods_supported": ["S256"],
                "token_endpoint_auth_methods_supported": [
                    "none",
                    "client_secret_post",
                    "client_secret_basic",
                ],
                "scopes_supported": ["mcp:tools"],
            }
        )

    @server.custom_route("/oauth/register", methods=["POST"])
    async def oauth_dynamic_client_registration(request: Request) -> Response:
        try:
            raw_body = await request.json()
            payload = OAuthClientRegistrationRequestDTO.model_validate(raw_body)
        except Exception:
            return _oauth_error_response(
                McpOAuthError(
                    "invalid_client_metadata",
                    "Payload đăng ký OAuth client không hợp lệ.",
                )
            )

        async with container() as request_container:
            oauth_service = await request_container.get(McpOAuthService)
            try:
                registered = await oauth_service.register_client(payload)
            except McpOAuthError as exc:
                return _oauth_error_response(exc)
        return JSONResponse(
            status_code=201,
            content=registered.model_dump(mode="json", exclude_none=True),
        )

    @server.custom_route("/oauth/token", methods=["POST"])
    async def oauth_token_endpoint(request: Request) -> Response:
        content_type = (request.headers.get("content-type") or "").lower()
        if "application/json" in content_type:
            try:
                raw_body = await request.json()
                data: dict[str, Any] = raw_body if isinstance(raw_body, dict) else {}
            except Exception:
                data = {}
        else:
            form = await request.form()
            data = {k: str(v) for k, v in form.items()}

        basic_id, basic_secret = _extract_basic_credentials(request)
        grant_type = str(data.get("grant_type") or "").strip()
        client_id = str(data.get("client_id") or basic_id or "").strip()
        client_secret = (
            str(data.get("client_secret")).strip()
            if data.get("client_secret")
            else basic_secret
        )

        if not client_id:
            return _oauth_error_response(
                McpOAuthError("invalid_request", "Thiếu tham số client_id.")
            )

        async with container() as request_container:
            oauth_service = await request_container.get(McpOAuthService)
            token_repo = await request_container.get(IMcpTokenRepository)
            try:
                if grant_type == "authorization_code":
                    token_dto = await oauth_service.exchange_authorization_code(
                        code=str(data.get("code") or "").strip(),
                        client_id=client_id,
                        redirect_uri=str(data.get("redirect_uri") or "").strip(),
                        code_verifier=str(data.get("code_verifier") or "").strip(),
                        client_secret=client_secret,
                        token_repo=token_repo,
                    )
                elif grant_type == "refresh_token":
                    token_dto = await oauth_service.exchange_refresh_token(
                        refresh_token=str(data.get("refresh_token") or "").strip(),
                        client_id=client_id,
                        client_secret=client_secret,
                        token_repo=token_repo,
                    )
                else:
                    return _oauth_error_response(
                        McpOAuthError(
                            "unsupported_grant_type",
                            f"Grant type '{grant_type}' không được hỗ trợ.",
                        )
                    )
            except McpOAuthError as exc:
                return _oauth_error_response(exc)

        return JSONResponse(
            status_code=200,
            content=token_dto.model_dump(mode="json", exclude_none=True),
            headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
        )
