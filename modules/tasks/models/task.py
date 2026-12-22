from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.database.base import Base, TimestampMixin, ULIDPrimaryKeyMixin
from modules.tasks.domain.entities import TaskEntity
from modules.tasks.domain.enums import TaskPriority, TaskStatus


class TaskModel(Base, ULIDPrimaryKeyMixin, TimestampMixin):
    """Task / Issue model."""

    __tablename__ = "tasks"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    sequence_id: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), default=TaskStatus.TODO.value, index=True, nullable=False
    )
    priority: Mapped[str] = mapped_column(
        String(20), default=TaskPriority.MEDIUM.value, index=True, nullable=False
    )
    labels: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    workspace_id: Mapped[str] = mapped_column(
        String(26),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    project_id: Mapped[str] = mapped_column(
        String(26),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    assignee_ids: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"), default=list, nullable=False
    )
    start_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    due_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    position: Mapped[int] = mapped_column(Integer, default=1000, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    @classmethod
    def not_archived_expr(cls):
        return cls.archived_at.is_(None)

    @classmethod
    def archived_expr(cls):
        return cls.archived_at.isnot(None)

    @classmethod
    def status_in_expr(cls, statuses: Sequence[TaskStatus]):
        return cls.status.in_([s.value for s in statuses])

    @classmethod
    def priority_in_expr(cls, priorities: Sequence[TaskPriority]):
        return cls.priority.in_([p.value for p in priorities])

    def to_entity(self) -> TaskEntity:
        return TaskEntity(
            id=self.id,
            sequence_id=self.sequence_id or 1,
            name=self.name,
            status=TaskStatus(self.status),
            priority=TaskPriority(self.priority),
            labels=self.labels or [],
            workspace_id=self.workspace_id,
            project_id=self.project_id,
            assignee_ids=self.assignee_ids or [],
            position=self.position,
            start_date=self.start_date or self.created_at,
            due_date=self.due_date,
            archived_at=self.archived_at,
            description=self.description,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )
