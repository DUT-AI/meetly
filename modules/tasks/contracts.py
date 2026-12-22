"""Public contract for the Tasks module.

Other modules MUST import task abstractions, enums, entities, and DTOs
exclusively from here rather than from internal submodules (`domain`, `dtos`,
`models`, `repository`, `use_cases`).
"""

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from modules.tasks.domain.entities import TaskEntity
from modules.tasks.domain.enums import TaskPriority, TaskStatus
from modules.tasks.dtos.comment_dtos import TaskCommentResponseDTO
from modules.tasks.dtos.task_dtos import (
    PopulatedTaskResponseDTO,
    TaskListResponseDTO,
    TaskResponseDTO,
)


class ITaskGateway(Protocol):
    """Public gateway for syncing and querying tasks from other modules."""

    async def create(
        self,
        name: str,
        status: TaskStatus,
        workspace_id: str,
        project_id: str,
        position: int,
        priority: TaskPriority = TaskPriority.MEDIUM,
        labels: list[str] | None = None,
        start_date: datetime | None = None,
        due_date: datetime | None = None,
        assignee_ids: list[str] | None = None,
        description: str | None = None,
    ) -> TaskEntity: ...

    async def list_tasks(
        self,
        workspace_id: str,
        project_id: str | None = None,
        assignee_id: str | None = None,
        assignee_ids: Sequence[str] | None = None,
        status: TaskStatus | None = None,
        statuses: Sequence[TaskStatus] | None = None,
        priorities: Sequence[TaskPriority] | None = None,
        labels: Sequence[str] | None = None,
        search: str | None = None,
        due_date: datetime | None = None,
        include_archived: bool = False,
        archived_only: bool = False,
    ) -> list[TaskEntity]: ...

    async def update(
        self,
        task_id: str,
        name: str | None = None,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        labels: list[str] | None = None,
        project_id: str | None = None,
        assignee_ids: list[str] | None = None,
        start_date: datetime | None = None,
        due_date: datetime | None = None,
        clear_due_date: bool = False,
        archived_at: datetime | None = None,
        clear_archived_at: bool = False,
        description: str | None = None,
        position: int | None = None,
    ) -> TaskEntity: ...


class ITaskCreator(Protocol):
    """Application-level contract for creating a task with RBAC & notifications."""

    async def execute(
        self,
        name: str,
        status: TaskStatus,
        workspace_id: str,
        project_id: str,
        user_id: str,
        priority: TaskPriority = TaskPriority.MEDIUM,
        labels: list[str] | None = None,
        start_date: datetime | None = None,
        due_date: datetime | None = None,
        assignee_ids: list[str] | None = None,
        description: str | None = None,
    ) -> TaskResponseDTO: ...


class ITaskLister(Protocol):
    """Application-level contract for listing tasks with populated metadata."""

    async def execute(
        self,
        workspace_id: str,
        user_id: str,
        project_id: str | None = None,
        assignee_id: str | None = None,
        assignee_ids: Sequence[str] | None = None,
        status: TaskStatus | None = None,
        statuses: Sequence[TaskStatus] | None = None,
        priorities: Sequence[TaskPriority] | None = None,
        labels: Sequence[str] | None = None,
        search: str | None = None,
        due_date: datetime | None = None,
        include_archived: bool = False,
        archived_only: bool = False,
    ) -> TaskListResponseDTO: ...


class ITaskGetter(Protocol):
    """Application-level contract for fetching a single populated task."""

    async def execute(
        self, task_id: str, user_id: str
    ) -> PopulatedTaskResponseDTO: ...


class ITaskUpdater(Protocol):
    """Application-level contract for updating a task with activity log & notifications."""

    async def execute(
        self,
        task_id: str,
        user_id: str,
        name: str | None = None,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        labels: list[str] | None = None,
        project_id: str | None = None,
        assignee_ids: list[str] | None = None,
        start_date: datetime | None = None,
        due_date: datetime | None = None,
        clear_due_date: bool = False,
        archived: bool | None = None,
        description: str | None = None,
    ) -> TaskResponseDTO: ...


class ITaskCommentCreator(Protocol):
    """Application-level contract for creating a task comment with notifications."""

    async def execute(
        self,
        task_id: str,
        user_id: str,
        content: str,
        mentions: list[str] | None = None,
    ) -> TaskCommentResponseDTO: ...


__all__ = [
    "ITaskCommentCreator",
    "ITaskCreator",
    "ITaskGateway",
    "ITaskGetter",
    "ITaskLister",
    "ITaskUpdater",
    "PopulatedTaskResponseDTO",
    "TaskCommentResponseDTO",
    "TaskEntity",
    "TaskListResponseDTO",
    "TaskPriority",
    "TaskResponseDTO",
    "TaskStatus",
]
