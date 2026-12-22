from core.exceptions import ForbiddenException, NotFoundException
from core.utils.task_analytics import compute_task_analytics
from modules.members.contracts import IMemberGateway
from modules.projects.contracts import IProjectGateway, ProjectAnalyticsDTO
from modules.tasks.domain.interfaces import ITaskRepository
from modules.workspaces.contracts import WorkspaceAnalyticsDTO


class GetProjectAnalyticsUseCase:
    """Compute task analytics for a project."""

    def __init__(
        self,
        project_repo: IProjectGateway,
        member_repo: IMemberGateway,
        task_repo: ITaskRepository,
    ) -> None:
        self.project_repo = project_repo
        self.member_repo = member_repo
        self.task_repo = task_repo

    async def execute(self, project_id: str, user_id: str) -> ProjectAnalyticsDTO:
        proj = await self.project_repo.get_by_id(project_id)
        if not proj:
            raise NotFoundException("Project not found.")

        member = await self.member_repo.get_member(proj.workspace_id, user_id)
        if not member:
            raise ForbiddenException("Unauthorized.")

        tasks = await self.task_repo.list_tasks(
            workspace_id=proj.workspace_id, project_id=project_id
        )
        return compute_task_analytics(tasks, ProjectAnalyticsDTO)


class GetWorkspaceAnalyticsUseCase:
    """Compute task analytics for a workspace."""

    def __init__(
        self,
        member_repo: IMemberGateway,
        task_repo: ITaskRepository,
    ) -> None:
        self.member_repo = member_repo
        self.task_repo = task_repo

    async def execute(self, workspace_id: str, user_id: str) -> WorkspaceAnalyticsDTO:
        member = await self.member_repo.get_member(workspace_id, user_id)
        if not member:
            raise ForbiddenException("Unauthorized.")

        tasks = await self.task_repo.list_tasks(workspace_id=workspace_id)
        return compute_task_analytics(tasks, WorkspaceAnalyticsDTO)
