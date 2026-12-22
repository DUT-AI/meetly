from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from modules.members.contracts import MemberResponseDTO
from modules.projects.contracts import ProjectResponseDTO
from modules.tasks.domain.enums import TaskPriority, TaskStatus
from modules.workspaces.contracts import WorkspaceInfoResponseDTO


class TaskCreateDTO(BaseModel):
    name: str
    status: TaskStatus
    priority: TaskPriority = TaskPriority.MEDIUM
    labels: list[str] = Field(default_factory=list)
    workspace_id: str
    project_id: str
    start_date: datetime | str | None = None
    due_date: datetime | str | None = None
    assignee_ids: list[str] = Field(default_factory=list)
    description: str | None = None


class TaskUpdateDTO(BaseModel):
    name: str | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    labels: list[str] | None = None
    project_id: str | None = None
    start_date: datetime | str | None = None
    due_date: datetime | str | None = None
    archived: bool | None = None
    assignee_ids: list[str] | None = None
    description: str | None = None


class TaskBulkItemDTO(BaseModel):
    id: str = Field(alias="$id", default="")
    status: TaskStatus
    position: int

    model_config = ConfigDict(populate_by_name=True)


class TaskBulkUpdateDTO(BaseModel):
    tasks: list[TaskBulkItemDTO]


class TaskResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    sequence_id: int = 1
    identifier: str | None = None
    name: str
    status: TaskStatus
    priority: TaskPriority = TaskPriority.MEDIUM
    labels: list[str] = Field(default_factory=list)
    workspace_id: str
    project_id: str
    assignee_ids: list[str] = Field(default_factory=list)
    position: int
    start_date: datetime | None = None
    due_date: datetime | None = None
    archived_at: datetime | None = None
    description: str | None = None
    created_at: datetime
    updated_at: datetime


class PopulatedTaskResponseDTO(TaskResponseDTO):
    project: ProjectResponseDTO
    assignees: list[MemberResponseDTO] = Field(default_factory=list)
    workspace: WorkspaceInfoResponseDTO | None = None


class TaskListResponseDTO(BaseModel):
    documents: list[PopulatedTaskResponseDTO]
    total: int
