from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse

from apps.api.deps.auth import CurrentUser
from apps.api.schemas import DataResponse
from modules.mcp.dtos.token_dtos import (
    McpTokenCreatedResponseDTO,
    McpTokenCreateDTO,
    McpTokenListResponseDTO,
    McpTokenResponseDTO,
)
from modules.mcp.protocol.mcp_server import McpAuthError, McpServerHandler
from modules.mcp.use_cases.token_use_cases import (
    CreateMcpTokenUseCase,
    ListMcpTokensUseCase,
    RevokeMcpTokenUseCase,
)

router = APIRouter(prefix="/api/v1/mcp/tokens", tags=["MCP"])
mcp_protocol_router = APIRouter(tags=["MCP Protocol"])


@router.get(
    "",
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
    "",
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
    "/{token_id}",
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


@mcp_protocol_router.post(
    "/mcp",
    summary="Meetly Remote MCP Server (Streamable HTTP / JSON-RPC 2.0)",
)
@inject
async def mcp_streamable_http_endpoint(
    request: Request,
    handler: FromDishka[McpServerHandler],
) -> Response:
    try:
        user_id, token_id = await handler.authenticate_bearer(
            request.headers.get("authorization")
        )
    except McpAuthError as exc:
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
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
