from datetime import datetime

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Query, status
from pydantic import BaseModel

from apps.api.deps.auth import CurrentUser
from apps.api.schemas import DataResponse, DeletedEntityDTO
from core.exceptions import BadRequestException
from modules.tasks.domain.enums import TaskPriority, TaskStatus
from modules.tasks.dtos.activity_dtos import TaskActivityResponseDTO
from modules.tasks.dtos.comment_dtos import (
    TaskCommentCreateDTO,
    TaskCommentResponseDTO,
    TaskCommentUpdateDTO,
)
from modules.tasks.dtos.task_dtos import (
    PopulatedTaskResponseDTO,
    TaskBulkUpdateDTO,
    TaskCreateDTO,
    TaskListResponseDTO,
    TaskResponseDTO,
    TaskUpdateDTO,
)
from modules.tasks.use_cases import (
    BulkUpdateTasksUseCase,
    CreateTaskCommentUseCase,
    CreateTaskUseCase,
    DeleteTaskCommentUseCase,
    DeleteTaskUseCase,
    GetTaskUseCase,
    ListMyGlobalTasksUseCase,
    ListTaskActivitiesUseCase,
    ListTaskCommentsUseCase,
    ListTasksUseCase,
    UpdateTaskCommentUseCase,
    UpdateTaskUseCase,
)


class BulkUpdateResultDTO(BaseModel):
    updatedTasks: list[TaskResponseDTO]
    workspaceId: str
    workspace_id: str


def _parse_iso_datetime(
    value: datetime | str | None, field_name: str
) -> datetime | None:
    """Parse ISO-8601 datetime string strictly instead of silently swallowing invalid input."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise BadRequestException(
            f"Invalid {field_name} format: '{value}'. Expected ISO-8601 datetime string."
        ) from exc


def _parse_due_date(value: datetime | str | None) -> datetime | None:
    return _parse_iso_datetime(value, "due_date")


def _split_csv_param(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def _parse_statuses(raw: str | None) -> list[TaskStatus] | None:
    parts = _split_csv_param(raw)
    if not parts:
        return None
    parsed: list[TaskStatus] = []
    for p in parts:
        try:
            parsed.append(TaskStatus(p))
        except ValueError as exc:
            raise BadRequestException(f"Invalid status value: '{p}'.") from exc
    return parsed


def _parse_priorities(raw: str | None) -> list[TaskPriority] | None:
    parts = _split_csv_param(raw)
    if not parts:
        return None
    parsed: list[TaskPriority] = []
    for p in parts:
        try:
            parsed.append(TaskPriority(p))
        except ValueError as exc:
            raise BadRequestException(f"Invalid priority value: '{p}'.") from exc
    return parsed


router = APIRouter(prefix="/api/v1/tasks", tags=["Tasks"])


@router.get(
    "/my-tasks",
    response_model=DataResponse[TaskListResponseDTO],
    summary="List all tasks assigned to the current user across all workspaces",
)
@inject
async def list_my_global_tasks(
    current_user: CurrentUser,
    use_case: FromDishka[ListMyGlobalTasksUseCase],
    task_status: str | None = Query(None, alias="status"),
    priority: str | None = Query(None),
    labels: str | None = Query(None),
    search: str | None = Query(None),
    due_date: datetime | str | None = Query(None, alias="dueDate"),
    include_archived: bool = Query(False, alias="includeArchived"),
) -> DataResponse[TaskListResponseDTO]:
    parsed_due_date = _parse_iso_datetime(due_date, "due_date")
    result = await use_case.execute(
        user_id=str(current_user.id),
        statuses=_parse_statuses(task_status),
        priorities=_parse_priorities(priority),
        labels=_split_csv_param(labels) or None,
        search=search,
        due_date=parsed_due_date,
        include_archived=include_archived,
    )
    return DataResponse(data=result)


@router.get(
    "",
    response_model=DataResponse[TaskListResponseDTO],
    summary="List tasks with multi-value query filters",
)
@inject
async def list_tasks(
    current_user: CurrentUser,
    use_case: FromDishka[ListTasksUseCase],
    workspace_id: str = Query(..., alias="workspaceId"),
    project_id: str | None = Query(None, alias="projectId"),
    assignee_id: str | None = Query(None, alias="assigneeId"),
    task_status: str | None = Query(None, alias="status"),
    priority: str | None = Query(None),
    labels: str | None = Query(None),
    search: str | None = Query(None),
    due_date: datetime | str | None = Query(None, alias="dueDate"),
    include_archived: bool = Query(False, alias="includeArchived"),
    archived_only: bool = Query(False, alias="archivedOnly"),
) -> DataResponse[TaskListResponseDTO]:
    parsed_due_date = _parse_iso_datetime(due_date, "due_date")
    result = await use_case.execute(
        workspace_id=workspace_id,
        user_id=str(current_user.id),
        project_id=project_id,
        assignee_ids=_split_csv_param(assignee_id) or None,
        statuses=_parse_statuses(task_status),
        priorities=_parse_priorities(priority),
        labels=_split_csv_param(labels) or None,
        search=search,
        due_date=parsed_due_date,
        include_archived=include_archived,
        archived_only=archived_only,
    )
    return DataResponse(data=result)


@router.post(
    "",
    response_model=DataResponse[TaskResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create a new task",
)
@inject
async def create_task(
    payload: TaskCreateDTO,
    current_user: CurrentUser,
    use_case: FromDishka[CreateTaskUseCase],
) -> DataResponse[TaskResponseDTO]:
    parsed_start_date = _parse_iso_datetime(payload.start_date, "start_date")
    parsed_due_date = _parse_iso_datetime(payload.due_date, "due_date")
    result = await use_case.execute(
        name=payload.name,
        status=payload.status,
        workspace_id=payload.workspace_id,
        project_id=payload.project_id,
        user_id=str(current_user.id),
        priority=payload.priority,
        labels=payload.labels,
        start_date=parsed_start_date,
        due_date=parsed_due_date,
        assignee_ids=payload.assignee_ids,
        description=payload.description,
    )
    return DataResponse(data=result)


@router.get(
    "/{task_id}",
    response_model=DataResponse[PopulatedTaskResponseDTO],
    summary="Get single task details",
)
@inject
async def get_task(
    task_id: str,
    current_user: CurrentUser,
    use_case: FromDishka[GetTaskUseCase],
) -> DataResponse[PopulatedTaskResponseDTO]:
    result = await use_case.execute(
        task_id=task_id,
        user_id=str(current_user.id),
    )
    return DataResponse(data=result)


@router.patch(
    "/{task_id}",
    response_model=DataResponse[TaskResponseDTO],
    summary="Update task",
)
@inject
async def update_task(
    task_id: str,
    payload: TaskUpdateDTO,
    current_user: CurrentUser,
    use_case: FromDishka[UpdateTaskUseCase],
) -> DataResponse[TaskResponseDTO]:
    parsed_start_date = None
    if "start_date" in payload.model_fields_set:
        if payload.start_date is None or payload.start_date == "":
            raise BadRequestException("start_date cannot be null.")
        parsed_start_date = _parse_iso_datetime(payload.start_date, "start_date")

    clear_due_date = False
    parsed_due_date = None
    if "due_date" in payload.model_fields_set:
        if payload.due_date is None or payload.due_date == "":
            clear_due_date = True
        else:
            parsed_due_date = _parse_iso_datetime(payload.due_date, "due_date")

    result = await use_case.execute(
        task_id=task_id,
        user_id=str(current_user.id),
        name=payload.name,
        status=payload.status,
        priority=payload.priority,
        labels=payload.labels,
        project_id=payload.project_id,
        assignee_ids=payload.assignee_ids,
        start_date=parsed_start_date,
        due_date=parsed_due_date,
        clear_due_date=clear_due_date,
        archived=payload.archived,
        description=payload.description,
    )
    return DataResponse(data=result)


@router.post(
    "/bulk-update",
    response_model=DataResponse[BulkUpdateResultDTO],
    summary="Bulk update task positions and status",
)
@inject
async def bulk_update_tasks(
    payload: TaskBulkUpdateDTO,
    current_user: CurrentUser,
    use_case: FromDishka[BulkUpdateTasksUseCase],
) -> DataResponse[BulkUpdateResultDTO]:
    updated = await use_case.execute(
        items=payload.tasks,
        user_id=str(current_user.id),
    )
    workspace_id = updated[0].workspace_id if updated else ""
    return DataResponse(
        data=BulkUpdateResultDTO(
            updatedTasks=updated,
            workspaceId=workspace_id,
            workspace_id=workspace_id,
        )
    )


@router.delete(
    "/{task_id}",
    response_model=DataResponse[DeletedEntityDTO],
    summary="Delete task",
)
@inject
async def delete_task(
    task_id: str,
    current_user: CurrentUser,
    use_case: FromDishka[DeleteTaskUseCase],
) -> DataResponse[DeletedEntityDTO]:
    await use_case.execute(
        task_id=task_id,
        user_id=str(current_user.id),
    )
    return DataResponse(data=DeletedEntityDTO(id=task_id))


# --- Task Activities Endpoints ---


@router.get(
    "/{task_id}/activities",
    response_model=DataResponse[list[TaskActivityResponseDTO]],
    summary="List chronological activity history for a task",
)
@inject
async def list_task_activities(
    task_id: str,
    current_user: CurrentUser,
    use_case: FromDishka[ListTaskActivitiesUseCase],
) -> DataResponse[list[TaskActivityResponseDTO]]:
    result = await use_case.execute(
        task_id=task_id,
        user_id=str(current_user.id),
    )
    return DataResponse(data=result)


# --- Task Comments Endpoints ---


@router.get(
    "/{task_id}/comments",
    response_model=DataResponse[list[TaskCommentResponseDTO]],
    summary="List comments for a task",
)
@inject
async def list_task_comments(
    task_id: str,
    current_user: CurrentUser,
    use_case: FromDishka[ListTaskCommentsUseCase],
) -> DataResponse[list[TaskCommentResponseDTO]]:
    result = await use_case.execute(
        task_id=task_id,
        user_id=str(current_user.id),
    )
    return DataResponse(data=result)


@router.post(
    "/{task_id}/comments",
    response_model=DataResponse[TaskCommentResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create a new task comment",
)
@inject
async def create_task_comment(
    task_id: str,
    payload: TaskCommentCreateDTO,
    current_user: CurrentUser,
    use_case: FromDishka[CreateTaskCommentUseCase],
) -> DataResponse[TaskCommentResponseDTO]:
    result = await use_case.execute(
        task_id=task_id,
        user_id=str(current_user.id),
        content=payload.content,
        mentions=payload.mentions,
    )
    return DataResponse(data=result)


@router.patch(
    "/{task_id}/comments/{comment_id}",
    response_model=DataResponse[TaskCommentResponseDTO],
    summary="Update a task comment",
)
@inject
async def update_task_comment(
    task_id: str,
    comment_id: str,
    payload: TaskCommentUpdateDTO,
    current_user: CurrentUser,
    use_case: FromDishka[UpdateTaskCommentUseCase],
) -> DataResponse[TaskCommentResponseDTO]:
    result = await use_case.execute(
        task_id=task_id,
        comment_id=comment_id,
        user_id=str(current_user.id),
        content=payload.content,
        mentions=payload.mentions,
    )
    return DataResponse(data=result)


@router.delete(
    "/{task_id}/comments/{comment_id}",
    response_model=DataResponse[DeletedEntityDTO],
    summary="Delete a task comment",
)
@inject
async def delete_task_comment(
    task_id: str,
    comment_id: str,
    current_user: CurrentUser,
    use_case: FromDishka[DeleteTaskCommentUseCase],
) -> DataResponse[DeletedEntityDTO]:
    await use_case.execute(
        task_id=task_id,
        comment_id=comment_id,
        user_id=str(current_user.id),
    )
    return DataResponse(data=DeletedEntityDTO(id=comment_id))
