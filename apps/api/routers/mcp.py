import base64
from typing import Any

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Query, Request, Response, status
from fastapi.responses import JSONResponse

from apps.api.deps.auth import CurrentUser
from apps.api.schemas import DataResponse
from core.config.notification import notification_settings
from modules.mcp.domain.interfaces import IMcpTokenRepository
from modules.mcp.dtos.oauth_dtos import (
    OAuthApproveRequestDTO,
    OAuthApproveResponseDTO,
    OAuthClientInfoDTO,
    OAuthClientRegistrationRequestDTO,
    OAuthClientRegistrationResponseDTO,
    OAuthTokenResponseDTO,
)
from modules.mcp.dtos.token_dtos import (
    McpTokenCreatedResponseDTO,
    McpTokenCreateDTO,
    McpTokenListResponseDTO,
    McpTokenResponseDTO,
)
from modules.mcp.protocol.mcp_server import McpAuthError, McpServerHandler
from modules.mcp.services.oauth_service import McpOAuthError, McpOAuthService
from modules.mcp.use_cases.token_use_cases import (
    CreateMcpTokenUseCase,
    ListMcpTokensUseCase,
    RevokeMcpTokenUseCase,
)

router = APIRouter(prefix="/api/v1/mcp", tags=["MCP"])
mcp_protocol_router = APIRouter(tags=["MCP Protocol"])


def _resolve_public_base_url(request: Request) -> str:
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


# --- Personal Access Token Management (/api/v1/mcp/tokens) ---


@router.get(
    "/tokens",
    response_model=DataResponse[McpTokenListResponseDTO],
    summary="List MCP personal access tokens for the current user",
)
@inject
async def list_mcp_tokens(
    current_user: CurrentUser,
    use_case: FromDishka[ListMcpTokensUseCase],
) -> DataResponse[McpTokenListResponseDTO]:
    result = await use_case.execute(user_id=str(current_user.id))
    return DataResponse(data=result)


@router.post(
    "/tokens",
    response_model=DataResponse[McpTokenCreatedResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create a new MCP personal access token (raw secret returned once)",
)
@inject
async def create_mcp_token(
    payload: McpTokenCreateDTO,
    current_user: CurrentUser,
    use_case: FromDishka[CreateMcpTokenUseCase],
) -> DataResponse[McpTokenCreatedResponseDTO]:
    result = await use_case.execute(user_id=str(current_user.id), payload=payload)
    return DataResponse(data=result)


@router.delete(
    "/tokens/{token_id}",
    response_model=DataResponse[McpTokenResponseDTO],
    summary="Immediately revoke an MCP personal access token",
)
@inject
async def revoke_mcp_token(
    token_id: str,
    current_user: CurrentUser,
    use_case: FromDishka[RevokeMcpTokenUseCase],
) -> DataResponse[McpTokenResponseDTO]:
    result = await use_case.execute(token_id=token_id, user_id=str(current_user.id))
    return DataResponse(data=result)


# --- OAuth 2.1 Consent Helpers (/api/v1/mcp/oauth/*) ---


@router.get(
    "/oauth/client/{client_id}",
    response_model=DataResponse[OAuthClientInfoDTO],
    summary="Inspect a registered OAuth 2.1 client for the consent screen",
)
@inject
async def get_oauth_client_info(
    client_id: str,
    current_user: CurrentUser,
    oauth_service: FromDishka[McpOAuthService],
    redirect_uri: str = Query(...),
    scope: str = Query("mcp:tools"),
) -> Response:
    del current_user
    try:
        info = await oauth_service.resolve_client(
            client_id=client_id,
            redirect_uri=redirect_uri,
            scope=scope,
        )
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=DataResponse(data=info).model_dump(mode="json"),
        )
    except McpOAuthError as exc:
        return _oauth_error_response(exc)


@router.post(
    "/oauth/approve",
    response_model=DataResponse[OAuthApproveResponseDTO],
    summary="Approve an OAuth 2.1 authorization request and issue a PKCE authorization code",
)
@inject
async def approve_oauth_authorization(
    payload: OAuthApproveRequestDTO,
    current_user: CurrentUser,
    oauth_service: FromDishka[McpOAuthService],
) -> Response:
    try:
        redirect_url = await oauth_service.create_authorization_code(
            user_id=str(current_user.id),
            client_id=payload.client_id,
            redirect_uri=payload.redirect_uri,
            code_challenge=payload.code_challenge,
            code_challenge_method=payload.code_challenge_method,
            state=payload.state,
            scope=payload.scope,
        )
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=DataResponse(
                data=OAuthApproveResponseDTO(redirect_url=redirect_url)
            ).model_dump(mode="json"),
        )
    except McpOAuthError as exc:
        return _oauth_error_response(exc)


# --- OAuth 2.1 Discovery & Protocol Endpoints ---


@mcp_protocol_router.get(
    "/.well-known/oauth-protected-resource",
    summary="RFC 9728 OAuth 2.0 Protected Resource Metadata for Meetly MCP",
)
@mcp_protocol_router.get(
    "/.well-known/oauth-protected-resource/mcp",
    summary="RFC 9728 OAuth 2.0 Protected Resource Metadata (path-suffixed)",
)
async def oauth_protected_resource_metadata(request: Request) -> dict[str, Any]:
    base_url = _resolve_public_base_url(request)
    return {
        "resource": f"{base_url}/mcp",
        "authorization_servers": [base_url],
        "bearer_methods_supported": ["header"],
        "scopes_supported": ["mcp:tools"],
    }


@mcp_protocol_router.get(
    "/.well-known/oauth-authorization-server",
    summary="RFC 8414 OAuth 2.0 Authorization Server Metadata for Meetly MCP",
)
@mcp_protocol_router.get(
    "/.well-known/openid-configuration",
    summary="OpenID / OAuth Authorization Server Metadata alias for MCP clients",
)
async def oauth_authorization_server_metadata(request: Request) -> dict[str, Any]:
    base_url = _resolve_public_base_url(request)
    return {
        "issuer": base_url,
        "authorization_endpoint": f"{base_url}/oauth/authorize",
        "token_endpoint": f"{base_url}/oauth/token",
        "registration_endpoint": f"{base_url}/oauth/register",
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


@mcp_protocol_router.post(
    "/oauth/register",
    response_model=OAuthClientRegistrationResponseDTO,
    status_code=status.HTTP_201_CREATED,
    summary="RFC 7591 Dynamic Client Registration for Remote MCP clients",
)
@inject
async def oauth_dynamic_client_registration(
    payload: OAuthClientRegistrationRequestDTO,
    oauth_service: FromDishka[McpOAuthService],
) -> Response:
    try:
        registered = await oauth_service.register_client(payload)
        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content=registered.model_dump(mode="json", exclude_none=True),
        )
    except McpOAuthError as exc:
        return _oauth_error_response(exc)


@mcp_protocol_router.post(
    "/oauth/token",
    response_model=OAuthTokenResponseDTO,
    summary="OAuth 2.1 Token Endpoint (authorization_code with PKCE S256 & refresh_token)",
)
@inject
async def oauth_token_endpoint(
    request: Request,
    oauth_service: FromDishka[McpOAuthService],
    token_repo: FromDishka[IMcpTokenRepository],
) -> Response:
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
        status_code=status.HTTP_200_OK,
        content=token_dto.model_dump(mode="json", exclude_none=True),
        headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
    )


# --- Remote MCP Streamable HTTP Endpoint (/mcp) ---


@mcp_protocol_router.get(
    "/mcp",
    summary="Meetly Remote MCP GET probe (stateless Streamable HTTP)",
)
async def mcp_streamable_http_get_probe(request: Request) -> Response:
    base_url = _resolve_public_base_url(request)
    auth = request.headers.get("authorization")
    if not auth:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"error": "unauthorized"},
            headers={
                "WWW-Authenticate": (
                    f'Bearer resource_metadata="{base_url}/.well-known/oauth-protected-resource"'
                )
            },
        )
    return Response(
        status_code=status.HTTP_405_METHOD_NOT_ALLOWED,
        headers={"Allow": "POST"},
    )


@mcp_protocol_router.post(
    "/mcp",
    summary="Meetly Remote MCP Server (Streamable HTTP / JSON-RPC 2.0)",
)
@inject
async def mcp_streamable_http_endpoint(
    request: Request,
    handler: FromDishka[McpServerHandler],
) -> Response:
    base_url = _resolve_public_base_url(request)
    try:
        user_id, token_id = await handler.authenticate_bearer(
            request.headers.get("authorization")
        )
    except McpAuthError as exc:
        headers = (
            {
                "WWW-Authenticate": (
                    f'Bearer resource_metadata="{base_url}/.well-known/oauth-protected-resource"'
                )
            }
            if exc.status_code == 401
            else None
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.error.model_dump(mode="json")},
            headers=headers,
        )

    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "jsonrpc": "2.0",
                "id": None,
                "error": {
                    "code": -32700,
                    "message": "Parse error: invalid JSON payload.",
                },
            },
        )

    if isinstance(body, list):
        responses = []
        for item in body:
            if not isinstance(item, dict):
                responses.append(
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32600, "message": "Invalid Request."},
                    }
                )
                continue
            res = await handler.handle_jsonrpc(item, user_id=user_id, token_id=token_id)
            if res is not None:
                responses.append(res)
        if not responses:
            return Response(status_code=status.HTTP_202_ACCEPTED)
        return JSONResponse(status_code=status.HTTP_200_OK, content=responses)

    if not isinstance(body, dict):
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid Request."},
            },
        )

    rpc_response = await handler.handle_jsonrpc(
        body, user_id=user_id, token_id=token_id
    )
    if rpc_response is None:
        return Response(status_code=status.HTTP_202_ACCEPTED)
    return JSONResponse(status_code=status.HTTP_200_OK, content=rpc_response)
