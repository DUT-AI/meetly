from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from modules.tasks.domain.entities import TaskActivityEntity
from modules.tasks.domain.interfaces import ITaskActivityRepository
from modules.tasks.models.activity import TaskActivityModel


class SqlTaskActivityRepository(ITaskActivityRepository):
    """PostgreSQL implementation of ITaskActivityRepository."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_many(
        self,
        entries: Sequence[tuple[str, str, str, str, str | None, str | None]],
    ) -> list[TaskActivityEntity]:
        if not entries:
            return []

        models = [
            TaskActivityModel(
                task_id=task_id,
                workspace_id=workspace_id,
                actor_id=actor_id,
                field=field,
                old_value=old_value,
                new_value=new_value,
            )
            for task_id, workspace_id, actor_id, field, old_value, new_value in entries
        ]
        self.session.add_all(models)
        await self.session.flush()
        return [m.to_entity() for m in models]

    async def list_by_task(self, task_id: str) -> list[TaskActivityEntity]:
        stmt = TaskActivityModel.select_for_task(task_id)
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [m.to_entity() for m in models]
