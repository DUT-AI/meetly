from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, select
from sqlalchemy.orm import Mapped, mapped_column

from core.database.base import Base, ULIDPrimaryKeyMixin
from modules.tasks.domain.entities import TaskActivityEntity


class TaskActivityModel(Base, ULIDPrimaryKeyMixin):
    """Lightweight activity audit log for task property changes."""

    __tablename__ = "task_activities"
    __table_args__ = (
        Index("ix_task_activities_task_id_created_at", "task_id", "created_at"),
    )

    task_id: Mapped[str] = mapped_column(
        String(26),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    workspace_id: Mapped[str] = mapped_column(
        String(26),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    field: Mapped[str] = mapped_column(String(50), nullable=False)
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        index=True,
        nullable=False,
    )

    @classmethod
    def select_for_task(cls, task_id: str):
        return select(cls).where(cls.task_id == task_id).order_by(cls.created_at.asc())

    def to_entity(self) -> TaskActivityEntity:
        return TaskActivityEntity(
            id=self.id,
            task_id=self.task_id,
            workspace_id=self.workspace_id,
            actor_id=self.actor_id,
            field=self.field,
            old_value=self.old_value,
            new_value=self.new_value,
            created_at=self.created_at,
        )
