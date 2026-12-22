from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from modules.projects.contracts import IProjectGateway
from modules.projects.domain.interfaces import IProjectRepository
from modules.projects.repository.project_repository import SqlProjectRepository
from modules.projects.use_cases import (
    CreateProjectUseCase,
    DeleteProjectUseCase,
    GetProjectUseCase,
    ListProjectsUseCase,
    UpdateProjectUseCase,
)


class ProjectProvider(Provider):
    """Dishka provider for Projects domain module."""

    scope = Scope.REQUEST

    @provide
    def get_project_repository(self, session: AsyncSession) -> IProjectRepository:
        return SqlProjectRepository(session)

    @provide
    def get_project_gateway(self, repo: IProjectRepository) -> IProjectGateway:
        return repo

    create_project_uc = provide(CreateProjectUseCase)
    list_projects_uc = provide(ListProjectsUseCase)
    get_project_uc = provide(GetProjectUseCase)
    update_project_uc = provide(UpdateProjectUseCase)
    delete_project_uc = provide(DeleteProjectUseCase)
