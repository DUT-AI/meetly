from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from modules.mcp.domain.enums import McpErrorCode
from modules.members.domain.enums import MemberRole
from modules.tasks.domain.enums import TaskPriority, TaskStatus

MAX_BATCH_TASKS = 20


class McpErrorDTO(BaseModel):
    """Structured business error returned to AI Agents for self-correction."""

    code: McpErrorCode
    field: str | None = None
    message: str


class McpWorkspaceItemDTO(BaseModel):
    id: str
    name: str
    role: MemberRole


class McpListWorkspacesOutputDTO(BaseModel):
    workspaces: list[McpWorkspaceItemDTO]
    total: int


class McpListProjectsInputDTO(BaseModel):
    workspace_id: str = Field(..., min_length=1, description="Mã định danh Workspace.")


class McpProjectItemDTO(BaseModel):
    id: str
    name: str


class McpListProjectsOutputDTO(BaseModel):
    workspace_id: str
    projects: list[McpProjectItemDTO]
    total: int


class McpListMembersInputDTO(BaseModel):
    workspace_id: str = Field(..., min_length=1, description="Mã định danh Workspace.")
    search: str | None = Field(
        default=None,
        max_length=100,
        description="Lọc gần đúng theo tên hoặc email thành viên (không phân biệt hoa thường).",
    )


class McpMemberItemDTO(BaseModel):
    member_id: str
    user_id: str
    name: str
    email: str
    role: MemberRole


class McpListMembersOutputDTO(BaseModel):
    workspace_id: str
    members: list[McpMemberItemDTO]
    total: int


class McpSearchTasksInputDTO(BaseModel):
    workspace_id: str = Field(..., min_length=1)
    project_id: str = Field(..., min_length=1)
    search: str | None = Field(default=None, max_length=200)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    assignee_id: str | None = Field(
        default=None, description="member_id của người thực hiện."
    )
    limit: int = Field(default=20, ge=1, le=50)


class McpTaskSummaryDTO(BaseModel):
    id: str
    name: str
    status: TaskStatus
    priority: TaskPriority
    assignee_ids: list[str] = Field(default_factory=list)
    assignee_names: list[str] = Field(default_factory=list)
    due_date: datetime | None = None
    url: str


class McpSearchTasksOutputDTO(BaseModel):
    workspace_id: str
    project_id: str
    tasks: list[McpTaskSummaryDTO]
    total: int


class McpCreateTaskInputDTO(BaseModel):
    workspace_id: str = Field(..., min_length=1)
    project_id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    status: TaskStatus = Field(default=TaskStatus.TODO)
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM)
    labels: list[str] = Field(default_factory=list, max_length=20)
    due_date: str | None = Field(
        default=None,
        description="Hạn hoàn thành định dạng ISO-8601 (ví dụ: 2026-12-26T17:00:00+07:00 hoặc 2026-12-26).",
    )
    assignee_ids: list[str] = Field(
        default_factory=list,
        description="Danh sách member_id thuộc cùng Workspace.",
    )
    idempotency_key: str | None = Field(default=None, max_length=128)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Tiêu đề task không được để trống.")
        if len(cleaned) > 255:
            raise ValueError("Tiêu đề task không được vượt quá 255 ký tự.")
        return cleaned


class McpTaskResultDTO(BaseModel):
    id: str
    name: str
    status: TaskStatus
    priority: TaskPriority
    labels: list[str] = Field(default_factory=list)
    workspace_id: str
    project_id: str
    assignee_ids: list[str] = Field(default_factory=list)
    due_date: datetime | None = None
    url: str
    created_at: datetime


class McpBatchTaskItemDTO(BaseModel):
    name: str = Field(..., description="Tiêu đề task (1..255 ký tự).")
    project_id: str | None = Field(
        default=None,
        description="Mã Project riêng cho task này (mặc định dùng project_id chung của lô).",
    )
    description: str | None = None
    status: TaskStatus = Field(default=TaskStatus.TODO)
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM)
    labels: list[str] = Field(default_factory=list)
    due_date: str | None = None
    assignee_ids: list[str] = Field(default_factory=list)


class McpCreateTasksBatchInputDTO(BaseModel):
    workspace_id: str = Field(..., min_length=1)
    project_id: str = Field(..., min_length=1)
    tasks: list[McpBatchTaskItemDTO] = Field(
        ...,
        description="Danh sách từ 1 đến 20 task cần tạo.",
    )
    idempotency_key: str | None = Field(default=None, max_length=128)


class McpBatchTaskItemResultDTO(BaseModel):
    index: int
    success: bool
    task: McpTaskResultDTO | None = None
    error: McpErrorDTO | None = None


class McpCreateTasksBatchOutputDTO(BaseModel):
    total_requested: int
    succeeded_count: int
    failed_count: int
    results: list[McpBatchTaskItemResultDTO]
