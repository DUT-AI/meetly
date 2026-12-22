from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Query, Response, status
from fastapi.responses import JSONResponse

from apps.api.deps.auth import CurrentUser
from apps.api.schemas import DataResponse
from modules.mcp.dtos.oauth_dtos import (
    OAuthApproveRequestDTO,
    OAuthApproveResponseDTO,
    OAuthClientInfoDTO,
)
from modules.mcp.dtos.token_dtos import (
    McpTokenCreatedResponseDTO,
    McpTokenCreateDTO,
    McpTokenListResponseDTO,
    McpTokenResponseDTO,
)
from modules.mcp.services.oauth_service import McpOAuthError, McpOAuthService
from modules.mcp.use_cases.token_use_cases import (
    CreateMcpTokenUseCase,
    ListMcpTokensUseCase,
    RevokeMcpTokenUseCase,
)

router = APIRouter(prefix="/api/v1/mcp", tags=["MCP"])


def _oauth_error_response(exc: McpOAuthError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.error,
            "error_description": exc.error_description,
        },
    )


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
