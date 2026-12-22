from dishka import AsyncContainer
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult
from pydantic import ValidationError

from apps.mcp.auth import require_authenticated_actor
from apps.mcp.tools.common import (
    error_tool_result,
    ok_tool_result,
    validation_error_result,
)
from modules.mcp.dtos.tool_dtos import (
    McpBatchTaskItemDTO,
    McpCreateTaskInputDTO,
    McpCreateTasksBatchInputDTO,
    McpGetTaskInputDTO,
    McpSearchTasksInputDTO,
    McpUpdateTaskInputDTO,
)
from modules.mcp.use_cases.tool_use_cases import (
    McpCreateTasksBatchUseCase,
    McpCreateTaskUseCase,
    McpGetTaskUseCase,
    McpSearchTasksUseCase,
    McpToolError,
    McpUpdateTaskUseCase,
)
from modules.tasks.contracts import TaskPriority, TaskStatus


def register_task_tools(server: MCPServer, container: AsyncContainer) -> None:
    """Register task discovery, read, creation, batch creation, and update MCP tools."""

    @server.tool(
        name="search_tasks",
        description=(
            "Tìm kiếm và liệt kê các task hiện có trong một Project theo từ khóa, trạng thái, "
            "độ ưu tiên hoặc người thực hiện. Hữu ích để kiểm tra trùng lặp trước khi tạo task mới."
        ),
    )
    async def search_tasks(
        workspace_id: str,
        project_id: str,
        search: str | None = None,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        assignee_id: str | None = None,
        limit: int = 20,
    ) -> CallToolResult:
        user_id, _ = require_authenticated_actor()
        try:
            payload = McpSearchTasksInputDTO(
                workspace_id=workspace_id,
                project_id=project_id,
                search=search,
                status=status,
                priority=priority,
                assignee_id=assignee_id,
                limit=limit,
            )
        except ValidationError as exc:
            return validation_error_result(exc)

        async with container() as request_container:
            uc = await request_container.get(McpSearchTasksUseCase)
            try:
                return ok_tool_result(
                    await uc.execute(user_id=user_id, payload=payload)
                )
            except McpToolError as exc:
                return error_tool_result(exc.error)

    @server.tool(
        name="get_task",
        description=(
            "Xem chi tiết đầy đủ một công việc trên Meetly theo task_id "
            "(bao gồm mã ngắn identifier, mô tả, trạng thái, độ ưu tiên, nhãn, người thực hiện, ngày bắt đầu, hạn chót)."
        ),
    )
    async def get_task(task_id: str) -> CallToolResult:
        user_id, _ = require_authenticated_actor()
        try:
            payload = McpGetTaskInputDTO(task_id=task_id)
        except ValidationError as exc:
            return validation_error_result(exc)

        async with container() as request_container:
            uc = await request_container.get(McpGetTaskUseCase)
            try:
                return ok_tool_result(
                    await uc.execute(user_id=user_id, payload=payload)
                )
            except McpToolError as exc:
                return error_tool_result(exc.error)

    @server.tool(
        name="create_task",
        description=(
            "Tạo mới một task trong Project của Meetly (mặc định status=TODO, priority=MEDIUM). "
            "Trả về thông tin task vừa tạo kèm đường dẫn mở trực tiếp trên Meetly và tự động gửi thông báo giao việc."
        ),
    )
    async def create_task(
        workspace_id: str,
        project_id: str,
        name: str,
        description: str | None = None,
        status: TaskStatus = TaskStatus.TODO,
        priority: TaskPriority = TaskPriority.MEDIUM,
        labels: list[str] | None = None,
        due_date: str | None = None,
        assignee_ids: list[str] | None = None,
        idempotency_key: str | None = None,
    ) -> CallToolResult:
        user_id, token_id = require_authenticated_actor()
        try:
            payload = McpCreateTaskInputDTO(
                workspace_id=workspace_id,
                project_id=project_id,
                name=name,
                description=description,
                status=status,
                priority=priority,
                labels=labels or [],
                due_date=due_date,
                assignee_ids=assignee_ids or [],
                idempotency_key=idempotency_key,
            )
        except ValidationError as exc:
            return validation_error_result(exc)

        async with container() as request_container:
            uc = await request_container.get(McpCreateTaskUseCase)
            try:
                return ok_tool_result(
                    await uc.execute(
                        user_id=user_id,
                        token_id=token_id,
                        payload=payload,
                        tool_name="create_task",
                    )
                )
            except McpToolError as exc:
                return error_tool_result(exc.error)

    @server.tool(
        name="create_tasks_batch",
        description=(
            "Tạo hàng loạt từ 1 đến 20 task trong một lần gọi. Xử lý độc lập từng task (partial success), "
            "gửi thông báo riêng lẻ cho từng task tạo thành công và trả về báo cáo chi tiết từng mục."
        ),
    )
    async def create_tasks_batch(
        workspace_id: str,
        project_id: str,
        tasks: list[McpBatchTaskItemDTO],
        idempotency_key: str | None = None,
    ) -> CallToolResult:
        user_id, token_id = require_authenticated_actor()
        try:
            payload = McpCreateTasksBatchInputDTO(
                workspace_id=workspace_id,
                project_id=project_id,
                tasks=tasks,
                idempotency_key=idempotency_key,
            )
        except ValidationError as exc:
            return validation_error_result(exc)

        async with container() as request_container:
            uc = await request_container.get(McpCreateTasksBatchUseCase)
            try:
                return ok_tool_result(
                    await uc.execute(
                        user_id=user_id,
                        token_id=token_id,
                        payload=payload,
                    )
                )
            except McpToolError as exc:
                return error_tool_result(exc.error)

    @server.tool(
        name="update_task",
        description=(
            "Cập nhật thông tin một công việc hiện có trên Meetly (tên, mô tả, trạng thái, độ ưu tiên, "
            "nhãn, hạn chót, người thực hiện hoặc lưu trữ). Tự động ghi lịch sử hoạt động và gửi thông báo."
        ),
    )
    async def update_task(
        task_id: str,
        name: str | None = None,
        description: str | None = None,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        labels: list[str] | None = None,
        due_date: str | None = None,
        clear_due_date: bool = False,
        assignee_ids: list[str] | None = None,
        archived: bool | None = None,
    ) -> CallToolResult:
        user_id, token_id = require_authenticated_actor()
        try:
            payload = McpUpdateTaskInputDTO(
                task_id=task_id,
                name=name,
                description=description,
                status=status,
                priority=priority,
                labels=labels,
                due_date=due_date,
                clear_due_date=clear_due_date,
                assignee_ids=assignee_ids,
                archived=archived,
            )
        except ValidationError as exc:
            return validation_error_result(exc)

        async with container() as request_container:
            uc = await request_container.get(McpUpdateTaskUseCase)
            try:
                return ok_tool_result(
                    await uc.execute(
                        user_id=user_id,
                        token_id=token_id,
                        payload=payload,
                    )
                )
            except McpToolError as exc:
                return error_tool_result(exc.error)
