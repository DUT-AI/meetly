import json
from datetime import UTC, datetime
from typing import Any

from loguru import logger
from pydantic import BaseModel, ValidationError

from modules.mcp.domain.enums import McpErrorCode, McpTokenStatus
from modules.mcp.domain.interfaces import IMcpTokenRepository
from modules.mcp.dtos.tool_dtos import (
    McpCreateTaskInputDTO,
    McpCreateTasksBatchInputDTO,
    McpErrorDTO,
    McpListMembersInputDTO,
    McpListProjectsInputDTO,
    McpSearchTasksInputDTO,
)
from modules.mcp.services.guard_service import McpGuardService
from modules.mcp.services.token_crypto import hash_mcp_token, is_valid_mcp_token_format
from modules.mcp.use_cases.tool_use_cases import (
    McpContextUseCases,
    McpCreateTasksBatchUseCase,
    McpCreateTaskUseCase,
    McpSearchTasksUseCase,
    McpToolError,
)

MCP_PROTOCOL_VERSION = "2025-03-26"
MCP_SERVER_NAME = "meetly-mcp-server"
MCP_SERVER_VERSION = "1.0.0"

V1_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "list_workspaces",
        "description": (
            "Liệt kê toàn bộ Workspace mà người dùng hiện tại đang tham gia trên Meetly "
            "(trả về id, tên và vai trò). Luôn gọi công cụ này đầu tiên nếu chưa biết workspace_id."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "list_projects",
        "description": (
            "Liệt kê các Project thuộc một Workspace cụ thể mà người dùng có quyền truy cập. "
            "Dùng để ánh xạ tên dự án trong hội thoại sang project_id chính xác."
        ),
        "inputSchema": McpListProjectsInputDTO.model_json_schema(),
    },
    {
        "name": "list_workspace_members",
        "description": (
            "Liệt kê danh sách thành viên trong một Workspace (member_id, user_id, name, email, role), "
            "hỗ trợ lọc theo từ khóa search. Dùng để lấy member_id hợp lệ trước khi gán assignee_ids."
        ),
        "inputSchema": McpListMembersInputDTO.model_json_schema(),
    },
    {
        "name": "search_tasks",
        "description": (
            "Tìm kiếm và liệt kê các task hiện có trong một Project theo từ khóa, trạng thái, "
            "độ ưu tiên hoặc người thực hiện. Hữu ích để kiểm tra trùng lặp trước khi tạo task mới."
        ),
        "inputSchema": McpSearchTasksInputDTO.model_json_schema(),
    },
    {
        "name": "create_task",
        "description": (
            "Tạo mới một task trong Project của Meetly (mặc định status=TODO, priority=MEDIUM). "
            "Trả về thông tin task vừa tạo kèm đường dẫn mở trực tiếp trên Meetly và tự động gửi thông báo giao việc."
        ),
        "inputSchema": McpCreateTaskInputDTO.model_json_schema(),
    },
    {
        "name": "create_tasks_batch",
        "description": (
            "Tạo hàng loạt từ 1 đến 20 task trong một lần gọi. Xử lý độc lập từng task (partial success), "
            "gửi thông báo riêng lẻ cho từng task tạo thành công và trả về báo cáo chi tiết từng mục."
        ),
        "inputSchema": McpCreateTasksBatchInputDTO.model_json_schema(),
    },
]


class McpAuthError(Exception):
    """Authentication or rate-limit failure at the Remote MCP HTTP transport layer."""

    def __init__(self, status_code: int, code: McpErrorCode, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error = McpErrorDTO(code=code, field=None, message=message)


class McpServerHandler:
    """Stateless Remote MCP (Streamable HTTP / JSON-RPC 2.0) request handler."""

    def __init__(
        self,
        token_repo: IMcpTokenRepository,
        guard_service: McpGuardService,
        context_uc: McpContextUseCases,
        search_tasks_uc: McpSearchTasksUseCase,
        create_task_uc: McpCreateTaskUseCase,
        create_tasks_batch_uc: McpCreateTasksBatchUseCase,
    ) -> None:
        self.token_repo = token_repo
        self.guard_service = guard_service
        self.context_uc = context_uc
        self.search_tasks_uc = search_tasks_uc
        self.create_task_uc = create_task_uc
        self.create_tasks_batch_uc = create_tasks_batch_uc

    async def authenticate_bearer(
        self, authorization_header: str | None
    ) -> tuple[str, str]:
        """Validate Bearer token, enforce revocation/expiry/rate-limit, and touch last_used_at.

        Returns:
            (user_id, token_id)
        """
        if not authorization_header or not authorization_header.startswith("Bearer "):
            raise McpAuthError(
                status_code=401,
                code=McpErrorCode.UNAUTHORIZED,
                message="Thiếu header xác thực Authorization: Bearer <token>.",
            )

        raw_token = authorization_header[len("Bearer ") :].strip()
        if not is_valid_mcp_token_format(raw_token):
            raise McpAuthError(
                status_code=401,
                code=McpErrorCode.UNAUTHORIZED,
                message="Khóa truy cập MCP không hợp lệ.",
            )

        token_entity = await self.token_repo.get_by_hash(hash_mcp_token(raw_token))
        if not token_entity:
            raise McpAuthError(
                status_code=401,
                code=McpErrorCode.UNAUTHORIZED,
                message="Khóa truy cập MCP không hợp lệ.",
            )

        token_status = token_entity.status
        if token_status == McpTokenStatus.REVOKED:
            raise McpAuthError(
                status_code=401,
                code=McpErrorCode.TOKEN_REVOKED,
                message="Khóa truy cập MCP đã bị thu hồi.",
            )
        if token_status == McpTokenStatus.EXPIRED:
            raise McpAuthError(
                status_code=401,
                code=McpErrorCode.TOKEN_EXPIRED,
                message="Khóa truy cập MCP đã hết hạn. Vui lòng tạo khóa mới trên Meetly.",
            )

        allowed = await self.guard_service.check_rate_limit(token_entity.id)
        if not allowed:
            raise McpAuthError(
                status_code=429,
                code=McpErrorCode.RATE_LIMITED,
                message="Vượt quá giới hạn tần suất gọi công cụ MCP (60 yêu cầu/phút). Vui lòng thử lại sau.",
            )

        try:
            await self.token_repo.touch_last_used_at(token_entity.id, datetime.now(UTC))
        except Exception as exc:
            logger.warning(
                f"[MCP] Failed to update token last_used_at (token_id={token_entity.id}): {exc}"
            )

        return token_entity.user_id, token_entity.id

    async def handle_jsonrpc(
        self,
        body: dict[str, Any],
        user_id: str,
        token_id: str,
    ) -> dict[str, Any] | None:
        """Process a single JSON-RPC 2.0 MCP message.

        Returns None for JSON-RPC notifications (no 'id' field).
        """
        rpc_id = body.get("id")
        method = body.get("method")
        params = body.get("params") or {}

        if body.get("jsonrpc") != "2.0" or not isinstance(method, str):
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "error": {"code": -32600, "message": "Invalid JSON-RPC 2.0 request."},
            }

        # Notifications do not expect a JSON-RPC response body (HTTP 202)
        if rpc_id is None and method.startswith("notifications/"):
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {
                        "tools": {"listChanged": False},
                    },
                    "serverInfo": {
                        "name": MCP_SERVER_NAME,
                        "version": MCP_SERVER_VERSION,
                    },
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": rpc_id, "result": {}}

        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {"tools": V1_TOOL_DEFINITIONS},
            }

        if method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments") or {}
            if not isinstance(tool_name, str) or not isinstance(arguments, dict):
                return {
                    "jsonrpc": "2.0",
                    "id": rpc_id,
                    "error": {
                        "code": -32602,
                        "message": "Invalid params: 'name' (string) and 'arguments' (object) required.",
                    },
                }

            tool_result = await self._dispatch_tool(
                tool_name=tool_name,
                arguments=arguments,
                user_id=user_id,
                token_id=token_id,
            )
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": tool_result,
            }

        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    async def _dispatch_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        user_id: str,
        token_id: str,
    ) -> dict[str, Any]:
        try:
            result_dto: BaseModel
            if tool_name == "list_workspaces":
                result_dto = await self.context_uc.list_workspaces(user_id=user_id)
            elif tool_name == "list_projects":
                projects_payload = McpListProjectsInputDTO.model_validate(arguments)
                result_dto = await self.context_uc.list_projects(
                    user_id=user_id, payload=projects_payload
                )
            elif tool_name == "list_workspace_members":
                members_payload = McpListMembersInputDTO.model_validate(arguments)
                result_dto = await self.context_uc.list_workspace_members(
                    user_id=user_id, payload=members_payload
                )
            elif tool_name == "search_tasks":
                search_payload = McpSearchTasksInputDTO.model_validate(arguments)
                result_dto = await self.search_tasks_uc.execute(
                    user_id=user_id, payload=search_payload
                )
            elif tool_name == "create_task":
                create_payload = McpCreateTaskInputDTO.model_validate(arguments)
                result_dto = await self.create_task_uc.execute(
                    user_id=user_id,
                    token_id=token_id,
                    payload=create_payload,
                    tool_name="create_task",
                )
            elif tool_name == "create_tasks_batch":
                batch_payload = McpCreateTasksBatchInputDTO.model_validate(arguments)
                result_dto = await self.create_tasks_batch_uc.execute(
                    user_id=user_id,
                    token_id=token_id,
                    payload=batch_payload,
                )
            else:
                return self._format_tool_error(
                    McpErrorDTO(
                        code=McpErrorCode.VALIDATION_ERROR,
                        field="name",
                        message=(
                            f"Công cụ '{tool_name}' không được hỗ trợ trong phiên bản v1 "
                            "(chỉ hỗ trợ tra cứu ngữ cảnh và tạo mới task)."
                        ),
                    )
                )

            data = result_dto.model_dump(mode="json")
            return {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(data, ensure_ascii=False),
                    }
                ],
                "structuredContent": data,
                "isError": False,
            }

        except McpToolError as exc:
            return self._format_tool_error(exc.error)
        except ValidationError as exc:
            errors = exc.errors()
            first: dict[str, Any] = dict(errors[0]) if errors else {}
            loc = first.get("loc") or ()
            field_name = ".".join(str(part) for part in loc) if loc else None
            return self._format_tool_error(
                McpErrorDTO(
                    code=McpErrorCode.VALIDATION_ERROR,
                    field=field_name,
                    message=str(first.get("msg") or "Dữ liệu đầu vào không hợp lệ."),
                )
            )

    @staticmethod
    def _format_tool_error(error: McpErrorDTO) -> dict[str, Any]:
        payload = error.model_dump(mode="json")
        return {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(payload, ensure_ascii=False),
                }
            ],
            "structuredContent": payload,
            "isError": True,
        }
