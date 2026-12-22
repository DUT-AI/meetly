from core.exceptions import ForbiddenException, NotFoundException
from modules.identity.contracts import IIdentityGateway
from modules.members.contracts import IMemberGateway
from modules.tasks.domain.interfaces import ITaskActivityRepository, ITaskRepository
from modules.tasks.dtos.activity_dtos import TaskActivityResponseDTO
from modules.tasks.dtos.comment_dtos import TaskCommentUserDTO


class ListTaskActivitiesUseCase:
    """List chronological activity log for a task with populated actor details."""

    def __init__(
        self,
        activity_repo: ITaskActivityRepository,
        task_repo: ITaskRepository,
        member_repo: IMemberGateway,
        manage_client: IIdentityGateway,
    ) -> None:
        self.activity_repo = activity_repo
        self.task_repo = task_repo
        self.member_repo = member_repo
        self.manage_client = manage_client

    async def execute(
        self, task_id: str, user_id: str
    ) -> list[TaskActivityResponseDTO]:
        task = await self.task_repo.get_by_id(task_id)
        if not task:
            raise NotFoundException("Task not found.")

        member = await self.member_repo.get_member(task.workspace_id, user_id)
        if not member:
            raise ForbiddenException("Unauthorized.")

        activities = await self.activity_repo.list_by_task(task_id)
        if not activities:
            return []

        user_map: dict[str, TaskCommentUserDTO] = {}
        try:
            users = await self.manage_client.list_users()
            for u in users:
                user_map[str(u.id)] = TaskCommentUserDTO(
                    id=str(u.id),
                    name=u.name or f"User {u.id}",
                    email=u.email or "",
                    avatar_url=u.avatar_url,
                )
        except Exception:
            pass

        result: list[TaskActivityResponseDTO] = []
        for act in activities:
            actor = user_map.get(str(act.actor_id))
            if not actor:
                actor = TaskCommentUserDTO(
                    id=str(act.actor_id),
                    name="Thành viên",
                    email="",
                    avatar_url=None,
                )
            result.append(
                TaskActivityResponseDTO(
                    id=act.id,
                    task_id=act.task_id,
                    workspace_id=act.workspace_id,
                    actor_id=act.actor_id,
                    field=act.field,
                    old_value=act.old_value,
                    new_value=act.new_value,
                    created_at=act.created_at,
                    actor=actor,
                )
            )
        return result
