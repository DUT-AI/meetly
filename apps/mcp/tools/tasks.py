from typing import Annotated

from dishka import AsyncContainer
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, ToolAnnotations
from pydantic import Field, ValidationError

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

_READ_ONLY_ANNOTATIONS = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)
_CREATE_ANNOTATIONS = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=False,
    open_world_hint=False,
)
_UPDATE_ANNOTATIONS = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)


def register_task_tools(server: MCPServer, container: AsyncContainer) -> None:
    """Register task discovery, read, creation, batch creation, and update MCP tools."""

    @server.tool(
        name="search_tasks",
        title="Tìm kiếm công việc",
        description=(
            "Tìm kiếm và liệt kê các task hiện có trong một Project theo từ khóa, trạng thái, "
            "độ ưu tiên hoặc người thực hiện. Nên gọi trước khi tạo task mới để tránh trùng lặp."
        ),
        annotations=_READ_ONLY_ANNOTATIONS,
    )
    async def search_tasks(
        workspace_id: Annotated[
            str,
            Field(description="Mã định danh Workspace (lấy từ list_workspaces)."),
        ],
        project_id: Annotated[
            str,
            Field(description="Mã định danh Project (lấy từ list_projects)."),
        ],
        search: Annotated[
            str | None,
            Field(description="Từ khóa tìm kiếm theo tiêu đề hoặc mã task."),
        ] = None,
        status: Annotated[
            TaskStatus | None,
            Field(
                description="Lọc theo trạng thái: BACKLOG, TODO, IN_PROGRESS, IN_REVIEW, DONE."
            ),
        ] = None,
        priority: Annotated[
            TaskPriority | None,
            Field(description="Lọc theo độ ưu tiên: LOW, MEDIUM, HIGH, URGENT."),
        ] = None,
        assignee_id: Annotated[
            str | None,
            Field(
                description="Lọc theo member_id của người thực hiện (lấy từ list_workspace_members, không phải user_id)."
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(ge=1, le=50, description="Số lượng kết quả tối đa (1..50, mặc định 20)."),
        ] = 20,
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
        title="Xem chi tiết công việc",
        description=(
            "Xem chi tiết đầy đủ một công việc trên Meetly theo task_id "
            "(bao gồm mã ngắn identifier, mô tả, trạng thái, độ ưu tiên, nhãn, người thực hiện, ngày bắt đầu, hạn chót)."
        ),
        annotations=_READ_ONLY_ANNOTATIONS,
    )
    async def get_task(
        task_id: Annotated[
            str,
            Field(description="Mã định danh task (ULID, lấy từ search_tasks)."),
        ],
    ) -> CallToolResult:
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
        title="Tạo công việc mới",
        description=(
            "Tạo mới một task trong Project của Meetly (mặc định status=TODO, priority=MEDIUM). "
            "Trả về thông tin task vừa tạo kèm đường dẫn mở trực tiếp trên Meetly và tự động gửi thông báo giao việc."
        ),
        annotations=_CREATE_ANNOTATIONS,
    )
    async def create_task(
        workspace_id: Annotated[
            str,
            Field(description="Mã định danh Workspace (lấy từ list_workspaces)."),
        ],
        project_id: Annotated[
            str,
            Field(description="Mã định danh Project (lấy từ list_projects)."),
        ],
        name: Annotated[
            str,
            Field(
                description="Tiêu đề ngắn gọn, rõ hành động cho công việc (1..255 ký tự)."
            ),
        ],
        description: Annotated[
            str | None,
            Field(
                description="Mô tả chi tiết ngữ cảnh, yêu cầu hoặc tiêu chí hoàn thành (tối đa 10000 ký tự)."
            ),
        ] = None,
        status: Annotated[
            TaskStatus,
            Field(
                description="Trạng thái ban đầu: BACKLOG, TODO (mặc định), IN_PROGRESS, IN_REVIEW, DONE."
            ),
        ] = TaskStatus.TODO,
        priority: Annotated[
            TaskPriority,
            Field(
                description="Độ ưu tiên: LOW, MEDIUM (mặc định), HIGH, URGENT."
            ),
        ] = TaskPriority.MEDIUM,
        labels: Annotated[
            list[str] | None,
            Field(description="Danh sách nhãn phân loại ngắn (tối đa 20 nhãn)."),
        ] = None,
        due_date: Annotated[
            str | None,
            Field(
                description=(
                    "Hạn hoàn thành định dạng ISO-8601 kèm múi giờ +07:00 "
                    "(VD: '2026-12-26T17:00:00+07:00' hoặc '2026-12-26'). Để trống nếu người dùng không nêu."
                )
            ),
        ] = None,
        assignee_ids: Annotated[
            list[str] | None,
            Field(
                description="Danh sách member_id thuộc cùng Workspace (lấy từ list_workspace_members, KHÔNG dùng user_id)."
            ),
        ] = None,
        idempotency_key: Annotated[
            str | None,
            Field(
                description="Khóa chống tạo trùng nếu retry (VD: 'meeting-2026-12-22-item-1')."
            ),
        ] = None,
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
        title="Tạo hàng loạt công việc",
        description=(
            "Tạo hàng loạt từ 1 đến 20 task trong một lần gọi. Xử lý độc lập từng task (partial success), "
            "gửi thông báo riêng lẻ cho từng task tạo thành công và trả về báo cáo chi tiết từng mục. "
            "Nên trình bày danh sách cho người dùng xác nhận trước khi gọi."
        ),
        annotations=_CREATE_ANNOTATIONS,
    )
    async def create_tasks_batch(
        workspace_id: Annotated[
            str,
            Field(description="Mã định danh Workspace chung cho cả lô task."),
        ],
        project_id: Annotated[
            str,
            Field(
                description="Mã định danh Project mặc định cho các task trong lô (có thể ghi đè theo từng task)."
            ),
        ],
        tasks: Annotated[
            list[McpBatchTaskItemDTO],
            Field(
                description="Danh sách từ 1 đến 20 task cần tạo (mỗi task dùng member_id cho assignee_ids và ISO-8601 +07:00 cho due_date)."
            ),
        ],
        idempotency_key: Annotated[
            str | None,
            Field(
                description="Khóa chống tạo trùng cả lô khi retry (VD: 'meeting-notes-2026-12-22')."
            ),
        ] = None,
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
        title="Cập nhật công việc",
        description=(
            "Cập nhật thông tin một công việc hiện có trên Meetly (tên, mô tả, trạng thái, độ ưu tiên, "
            "nhãn, hạn chót, người thực hiện hoặc lưu trữ). Chỉ truyền các trường cần thay đổi; "
            "tự động ghi lịch sử hoạt động và gửi thông báo."
        ),
        annotations=_UPDATE_ANNOTATIONS,
    )
    async def update_task(
        task_id: Annotated[
            str,
            Field(description="Mã định danh task cần cập nhật (ULID)."),
        ],
        name: Annotated[
            str | None,
            Field(description="Tiêu đề mới (1..255 ký tự). Bỏ qua nếu không đổi."),
        ] = None,
        description: Annotated[
            str | None,
            Field(description="Mô tả mới (ghi đè mô tả cũ). Bỏ qua nếu không đổi."),
        ] = None,
        status: Annotated[
            TaskStatus | None,
            Field(
                description="Trạng thái mới: BACKLOG, TODO, IN_PROGRESS, IN_REVIEW, DONE."
            ),
        ] = None,
        priority: Annotated[
            TaskPriority | None,
            Field(description="Độ ưu tiên mới: LOW, MEDIUM, HIGH, URGENT."),
        ] = None,
        labels: Annotated[
            list[str] | None,
            Field(description="Danh sách nhãn mới (ghi đè danh sách nhãn hiện tại)."),
        ] = None,
        due_date: Annotated[
            str | None,
            Field(
                description="Hạn hoàn thành mới định dạng ISO-8601 +07:00 (VD: '2026-12-26T17:00:00+07:00')."
            ),
        ] = None,
        clear_due_date: Annotated[
            bool,
            Field(description="Đặt true để xóa hẳn hạn hoàn thành hiện tại."),
        ] = False,
        assignee_ids: Annotated[
            list[str] | None,
            Field(
                description="Danh sách member_id mới (ghi đè danh sách hiện tại; lấy từ list_workspace_members, KHÔNG dùng user_id)."
            ),
        ] = None,
        archived: Annotated[
            bool | None,
            Field(
                description="true để lưu trữ (ẩn khỏi board), false để khôi phục. Nên xác nhận trước khi đặt true."
            ),
        ] = None,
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
