from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from modules.identity.contracts import IIdentityGateway
from modules.members.contracts import IMemberGateway
from modules.notifications.contracts import INotificationGateway
from modules.projects.contracts import IProjectGateway
from modules.tasks.contracts import (
    ITaskCommentCreator,
    ITaskCreator,
    ITaskGateway,
    ITaskGetter,
    ITaskLister,
    ITaskUpdater,
)
from modules.tasks.domain.interfaces import (
    ITaskActivityRepository,
    ITaskCommentRepository,
    ITaskRepository,
)
from modules.tasks.repository.activity_repository import SqlTaskActivityRepository
from modules.tasks.repository.comment_repository import SqlTaskCommentRepository
from modules.tasks.repository.task_repository import SqlTaskRepository
from modules.tasks.use_cases import (
    BulkUpdateTasksUseCase,
    CheckTaskDeadlinesUseCase,
    CreateTaskCommentUseCase,
    CreateTaskUseCase,
    DeleteTaskCommentUseCase,
    DeleteTaskUseCase,
    GetProjectAnalyticsUseCase,
    GetTaskUseCase,
    GetWorkspaceAnalyticsUseCase,
    ListMyGlobalTasksUseCase,
    ListTaskActivitiesUseCase,
    ListTaskCommentsUseCase,
    ListTasksUseCase,
    UpdateTaskCommentUseCase,
    UpdateTaskUseCase,
)
from modules.workspaces.contracts import IWorkspaceReader


class TaskProvider(Provider):
    """Dishka provider for Tasks domain module."""

    scope = Scope.REQUEST

    @provide
    def get_task_repository(self, session: AsyncSession) -> ITaskRepository:
        return SqlTaskRepository(session)

    @provide
    def get_task_gateway(self, repo: ITaskRepository) -> ITaskGateway:
        return repo

    @provide
    def get_task_comment_repository(
        self, session: AsyncSession
    ) -> ITaskCommentRepository:
        return SqlTaskCommentRepository(session)

    @provide
    def get_task_activity_repository(
        self, session: AsyncSession
    ) -> ITaskActivityRepository:
        return SqlTaskActivityRepository(session)

    @provide
    def get_create_task_uc(
        self,
        task_repo: ITaskRepository,
        member_repo: IMemberGateway,
        manage_client: IIdentityGateway,
        notification_dispatcher: INotificationGateway,
        activity_repo: ITaskActivityRepository,
    ) -> CreateTaskUseCase:
        return CreateTaskUseCase(
            task_repo=task_repo,
            member_repo=member_repo,
            manage_client=manage_client,
            notification_dispatcher=notification_dispatcher,
            activity_repo=activity_repo,
        )

    list_tasks_uc = provide(ListTasksUseCase)

    @provide
    def get_task_creator(self, uc: CreateTaskUseCase) -> ITaskCreator:
        return uc

    @provide
    def get_task_lister(self, uc: ListTasksUseCase) -> ITaskLister:
        return uc

    @provide
    def get_task_getter(self, uc: GetTaskUseCase) -> ITaskGetter:
        return uc

    @provide
    def get_task_updater(self, uc: UpdateTaskUseCase) -> ITaskUpdater:
        return uc

    @provide
    def get_task_comment_creator(
        self, uc: CreateTaskCommentUseCase
    ) -> ITaskCommentCreator:
        return uc

    list_my_global_tasks_uc = provide(ListMyGlobalTasksUseCase)
    get_task_uc = provide(GetTaskUseCase)

    @provide
    def get_update_task_uc(
        self,
        task_repo: ITaskRepository,
        member_repo: IMemberGateway,
        workspace_repo: IWorkspaceReader,
        project_repo: IProjectGateway,
        manage_client: IIdentityGateway,
        notification_dispatcher: INotificationGateway,
        activity_repo: ITaskActivityRepository,
    ) -> UpdateTaskUseCase:
        return UpdateTaskUseCase(
            task_repo=task_repo,
            member_repo=member_repo,
            workspace_repo=workspace_repo,
            project_repo=project_repo,
            manage_client=manage_client,
            notification_dispatcher=notification_dispatcher,
            activity_repo=activity_repo,
        )

    @provide
    def get_bulk_update_tasks_uc(
        self,
        task_repo: ITaskRepository,
        member_repo: IMemberGateway,
        workspace_repo: IWorkspaceReader,
        project_repo: IProjectGateway,
        manage_client: IIdentityGateway,
        notification_dispatcher: INotificationGateway,
        activity_repo: ITaskActivityRepository,
    ) -> BulkUpdateTasksUseCase:
        return BulkUpdateTasksUseCase(
            task_repo=task_repo,
            member_repo=member_repo,
            workspace_repo=workspace_repo,
            project_repo=project_repo,
            manage_client=manage_client,
            notification_dispatcher=notification_dispatcher,
            activity_repo=activity_repo,
        )

    delete_task_uc = provide(DeleteTaskUseCase)
    check_task_deadlines_uc = provide(CheckTaskDeadlinesUseCase)
    get_project_analytics_uc = provide(GetProjectAnalyticsUseCase)
    get_workspace_analytics_uc = provide(GetWorkspaceAnalyticsUseCase)

    list_task_comments_uc = provide(ListTaskCommentsUseCase)
    create_task_comment_uc = provide(CreateTaskCommentUseCase)
    update_task_comment_uc = provide(UpdateTaskCommentUseCase)
    delete_task_comment_uc = provide(DeleteTaskCommentUseCase)

    list_task_activities_uc = provide(ListTaskActivitiesUseCase)
