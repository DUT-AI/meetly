import re
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import String, cast, delete, false, func, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession

from modules.tasks.domain.entities import TaskEntity
from modules.tasks.domain.enums import TaskPriority, TaskStatus
from modules.tasks.domain.interfaces import ITaskRepository
from modules.tasks.models.task import TaskModel

_TASK_KEY_PATTERN = re.compile(r"^[A-Za-z0-9]+-(\d+)$")


class SqlTaskRepository(ITaskRepository):
    """PostgreSQL implementation of ITaskRepository."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _assignee_contains(self, assignee_id: str):
        if self.session.get_bind().dialect.name == "postgresql":
            return cast(TaskModel.assignee_ids, JSONB).contains([assignee_id])
        return cast(TaskModel.assignee_ids, String).contains(f'"{assignee_id}"')

    def _label_contains(self, label: str):
        if self.session.get_bind().dialect.name == "postgresql":
            return cast(TaskModel.labels, JSONB).contains([label])
        return cast(TaskModel.labels, String).contains(f'"{label}"')

    async def _next_sequence_id(self, project_id: str) -> int:
        stmt = select(func.coalesce(func.max(TaskModel.sequence_id), 0)).where(
            TaskModel.project_id == project_id
        )
        result = await self.session.execute(stmt)
        current_max = result.scalar_one() or 0
        return int(current_max) + 1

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
    ) -> TaskEntity:
        resolved_assignee_ids = (
            list(dict.fromkeys(assignee_ids)) if assignee_ids else []
        )
        next_seq = await self._next_sequence_id(project_id)
        resolved_start_date = start_date or datetime.now(UTC)

        model = TaskModel(
            name=name,
            sequence_id=next_seq,
            status=status.value,
            priority=priority.value,
            labels=labels or [],
            workspace_id=workspace_id,
            project_id=project_id,
            position=position,
            start_date=resolved_start_date,
            due_date=due_date,
            assignee_ids=resolved_assignee_ids,
            description=description,
        )
        self.session.add(model)
        await self.session.flush()

        return model.to_entity()

    async def get_by_id(self, task_id: str) -> TaskEntity | None:
        stmt = select(TaskModel).where(TaskModel.id == task_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        if not model:
            return None
        return model.to_entity()

    async def get_highest_position(
        self, workspace_id: str, status: TaskStatus
    ) -> int | None:
        stmt = (
            select(TaskModel.position)
            .where(
                TaskModel.workspace_id == workspace_id,
                TaskModel.status_in_expr([status]),
                TaskModel.not_archived_expr(),
            )
            .order_by(TaskModel.position.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    def _apply_common_filters(
        self,
        stmt,
        *,
        statuses: Sequence[TaskStatus] | None = None,
        priorities: Sequence[TaskPriority] | None = None,
        labels: Sequence[str] | None = None,
        search: str | None = None,
        due_date: datetime | None = None,
        include_archived: bool = False,
        archived_only: bool = False,
    ):
        if archived_only:
            stmt = stmt.where(TaskModel.archived_expr())
        elif not include_archived:
            stmt = stmt.where(TaskModel.not_archived_expr())

        if statuses:
            stmt = stmt.where(TaskModel.status_in_expr(statuses))

        if priorities:
            stmt = stmt.where(TaskModel.priority_in_expr(priorities))

        if labels:
            label_filters = [self._label_contains(lbl) for lbl in labels if lbl]
            if label_filters:
                stmt = stmt.where(or_(*label_filters))

        if due_date:
            stmt = stmt.where(TaskModel.due_date <= due_date)

        if search and search.strip():
            term = search.strip()
            key_match = _TASK_KEY_PATTERN.match(term)
            if key_match:
                seq_num = int(key_match.group(1))
                stmt = stmt.where(
                    or_(
                        TaskModel.name.ilike(f"%{term}%"),
                        TaskModel.sequence_id == seq_num,
                    )
                )
            elif term.isdigit():
                stmt = stmt.where(
                    or_(
                        TaskModel.name.ilike(f"%{term}%"),
                        TaskModel.sequence_id == int(term),
                    )
                )
            else:
                stmt = stmt.where(TaskModel.name.ilike(f"%{term}%"))

        return stmt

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
    ) -> list[TaskEntity]:
        stmt = (
            select(TaskModel)
            .where(TaskModel.workspace_id == workspace_id)
            .order_by(TaskModel.position.asc(), TaskModel.created_at.desc())
        )

        if project_id:
            stmt = stmt.where(TaskModel.project_id == project_id)

        merged_assignees: list[str] = []
        if assignee_ids:
            merged_assignees.extend(assignee_ids)
        if assignee_id and assignee_id not in merged_assignees:
            merged_assignees.append(assignee_id)
        if merged_assignees:
            stmt = stmt.where(
                or_(*[self._assignee_contains(a_id) for a_id in merged_assignees])
            )

        merged_statuses: list[TaskStatus] = []
        if statuses:
            merged_statuses.extend(statuses)
        if status and status not in merged_statuses:
            merged_statuses.append(status)

        stmt = self._apply_common_filters(
            stmt,
            statuses=merged_statuses or None,
            priorities=priorities,
            labels=labels,
            search=search,
            due_date=due_date,
            include_archived=include_archived,
            archived_only=archived_only,
        )

        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [m.to_entity() for m in models]

    async def list_by_workspace_ids(
        self,
        workspace_ids: Sequence[str],
        assignee_ids: Sequence[str] | None = None,
        status: TaskStatus | None = None,
        statuses: Sequence[TaskStatus] | None = None,
        priorities: Sequence[TaskPriority] | None = None,
        labels: Sequence[str] | None = None,
        search: str | None = None,
        due_date: datetime | None = None,
        include_archived: bool = False,
    ) -> list[TaskEntity]:
        if not workspace_ids:
            return []

        stmt = (
            select(TaskModel)
            .where(TaskModel.workspace_id.in_(workspace_ids))
            .order_by(
                TaskModel.due_date.asc().nulls_last(), TaskModel.created_at.desc()
            )
        )

        if assignee_ids is not None:
            assignee_filters = [self._assignee_contains(a_id) for a_id in assignee_ids]
            if assignee_filters:
                stmt = stmt.where(or_(*assignee_filters))
            else:
                stmt = stmt.where(false())

        merged_statuses: list[TaskStatus] = []
        if statuses:
            merged_statuses.extend(statuses)
        if status and status not in merged_statuses:
            merged_statuses.append(status)

        stmt = self._apply_common_filters(
            stmt,
            statuses=merged_statuses or None,
            priorities=priorities,
            labels=labels,
            search=search,
            due_date=due_date,
            include_archived=include_archived,
        )

        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [m.to_entity() for m in models]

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
    ) -> TaskEntity:
        stmt = select(TaskModel).where(TaskModel.id == task_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one()

        if name is not None:
            model.name = name
        if status is not None:
            model.status = status.value
        if priority is not None:
            model.priority = priority.value
        if labels is not None:
            model.labels = labels
        if project_id is not None and project_id != model.project_id:
            model.project_id = project_id
            model.sequence_id = await self._next_sequence_id(project_id)
        if start_date is not None:
            model.start_date = start_date
        if clear_due_date:
            model.due_date = None
        elif due_date is not None:
            model.due_date = due_date
        if clear_archived_at:
            model.archived_at = None
        elif archived_at is not None:
            model.archived_at = archived_at
        if description is not None:
            model.description = description
        if position is not None:
            model.position = position
        if assignee_ids is not None:
            model.assignee_ids = list(dict.fromkeys(assignee_ids))

        await self.session.flush()
        return model.to_entity()

    async def bulk_update_positions(
        self, updates: Sequence[tuple[str, TaskStatus, int]]
    ) -> list[TaskEntity]:
        updated_entities: list[TaskEntity] = []
        for task_id, status, position in updates:
            stmt = select(TaskModel).where(TaskModel.id == task_id)
            result = await self.session.execute(stmt)
            model = result.scalar_one_or_none()
            if model:
                model.status = status.value
                model.position = position
                updated_entities.append(model.to_entity())
        await self.session.flush()
        return updated_entities

    async def delete(self, task_id: str) -> None:
        stmt = delete(TaskModel).where(TaskModel.id == task_id)
        await self.session.execute(stmt)

    async def get_pending_tasks_with_deadlines(self) -> list[TaskEntity]:
        stmt = (
            select(TaskModel)
            .where(
                TaskModel.due_date.isnot(None),
                TaskModel.status != TaskStatus.DONE.value,
                TaskModel.not_archived_expr(),
            )
            .order_by(TaskModel.due_date.asc())
        )
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [m.to_entity() for m in models if m.assignee_ids]
