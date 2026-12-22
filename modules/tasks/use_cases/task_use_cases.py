import json
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from loguru import logger

from core.config.notification import notification_settings
from core.exceptions import (
    BadRequestException,
    ForbiddenException,
    NotFoundException,
)
from modules.identity.contracts import IIdentityGateway
from modules.members.contracts import (
    IMemberGateway,
    MemberEntity,
    MemberResponseDTO,
    MemberRole,
)
from modules.notifications.contracts import (
    INotificationGateway,
    NotificationMessage,
    RoomNotificationMessage,
)
from modules.projects.contracts import IProjectGateway, ProjectResponseDTO
from modules.tasks.domain.enums import TaskPriority, TaskStatus
from modules.tasks.domain.interfaces import ITaskActivityRepository, ITaskRepository
from modules.tasks.dtos.task_dtos import (
    PopulatedTaskResponseDTO,
    TaskBulkItemDTO,
    TaskListResponseDTO,
    TaskResponseDTO,
)
from modules.workspaces.contracts import IWorkspaceReader, WorkspaceInfoResponseDTO

STATUS_LABELS: dict[TaskStatus, str] = {
    TaskStatus.BACKLOG: "Tồn đọng (Backlog)",
    TaskStatus.TODO: "Cần làm (Todo)",
    TaskStatus.IN_PROGRESS: "Đang làm (In Progress)",
    TaskStatus.IN_REVIEW: "Đang duyệt (In Review)",
    TaskStatus.DONE: "Đã hoàn thành (Done)",
}

STATUS_COLORS: dict[TaskStatus, int] = {
    TaskStatus.DONE: 0x22C55E,
    TaskStatus.IN_PROGRESS: 0x3B82F6,
    TaskStatus.IN_REVIEW: 0xF59E0B,
    TaskStatus.TODO: 0x64748B,
    TaskStatus.BACKLOG: 0x94A3B8,
}


def _build_task_identifier(project_identifier: str | None, sequence_id: int) -> str:
    prefix = (project_identifier or "PRJ").upper()
    return f"{prefix}-{sequence_id}"


def _format_dt_iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


async def _build_user_info_map(
    manage_client: IIdentityGateway,
) -> dict[str, dict[str, str | None]]:
    """Fetch cached user directory map from IIdentityGateway."""
    user_info_map: dict[str, dict[str, str | None]] = {}
    try:
        users = await manage_client.list_users()
        for u in users:
            user_info_map[str(u.id)] = {
                "name": u.name,
                "email": u.email,
                "avatar_url": u.avatar_url,
            }
    except Exception:
        pass
    return user_info_map


async def _record_update_activities(
    activity_repo: ITaskActivityRepository | None,
    *,
    task_id: str,
    workspace_id: str,
    actor_id: str,
    old_name: str,
    new_name: str,
    old_status: TaskStatus,
    new_status: TaskStatus,
    old_priority: TaskPriority,
    new_priority: TaskPriority,
    old_labels: list[str],
    new_labels: list[str],
    old_start_date: datetime | None,
    new_start_date: datetime | None,
    old_due_date: datetime | None,
    new_due_date: datetime | None,
    old_archived_at: datetime | None,
    new_archived_at: datetime | None,
    old_description: str | None,
    new_description: str | None,
    old_assignee_ids: list[str],
    new_assignee_ids: list[str],
    member_repo: IMemberGateway,
    manage_client: IIdentityGateway,
) -> None:
    """Persist lightweight field-level activity diffs for a task update."""
    if not activity_repo:
        return

    entries: list[tuple[str, str, str, str, str | None, str | None]] = []

    if new_name.strip() != old_name.strip():
        entries.append((task_id, workspace_id, actor_id, "name", old_name, new_name))
    if new_status != old_status:
        entries.append(
            (
                task_id,
                workspace_id,
                actor_id,
                "status",
                old_status.value,
                new_status.value,
            )
        )
    if new_priority != old_priority:
        entries.append(
            (
                task_id,
                workspace_id,
                actor_id,
                "priority",
                old_priority.value,
                new_priority.value,
            )
        )
    if sorted(new_labels) != sorted(old_labels):
        entries.append(
            (
                task_id,
                workspace_id,
                actor_id,
                "labels",
                json.dumps(old_labels, ensure_ascii=False),
                json.dumps(new_labels, ensure_ascii=False),
            )
        )
    if old_start_date != new_start_date:
        entries.append(
            (
                task_id,
                workspace_id,
                actor_id,
                "start_date",
                _format_dt_iso(old_start_date),
                _format_dt_iso(new_start_date),
            )
        )
    if old_due_date != new_due_date:
        entries.append(
            (
                task_id,
                workspace_id,
                actor_id,
                "due_date",
                _format_dt_iso(old_due_date),
                _format_dt_iso(new_due_date),
            )
        )
    if (old_archived_at is None) != (new_archived_at is None):
        entries.append(
            (
                task_id,
                workspace_id,
                actor_id,
                "archived_at",
                _format_dt_iso(old_archived_at),
                _format_dt_iso(new_archived_at),
            )
        )
    if (old_description or "").strip() != (new_description or "").strip():
        entries.append(
            (
                task_id,
                workspace_id,
                actor_id,
                "description",
                None,
                "updated",
            )
        )
    if set(old_assignee_ids) != set(new_assignee_ids):
        try:
            ws_members = await member_repo.list_by_workspace(workspace_id)
            member_user_map = {m.id: str(m.user_id) for m in ws_members}
            user_info_map = await _build_user_info_map(manage_client)

            def _resolve_names(ids: list[str]) -> list[str]:
                names: list[str] = []
                for m_id in ids:
                    u_id = member_user_map.get(m_id)
                    u_name = user_info_map.get(u_id, {}).get("name") if u_id else None
                    names.append(u_name or m_id)
                return names

            entries.append(
                (
                    task_id,
                    workspace_id,
                    actor_id,
                    "assignee_ids",
                    json.dumps(_resolve_names(old_assignee_ids), ensure_ascii=False),
                    json.dumps(_resolve_names(new_assignee_ids), ensure_ascii=False),
                )
            )
        except Exception:
            entries.append(
                (
                    task_id,
                    workspace_id,
                    actor_id,
                    "assignee_ids",
                    json.dumps(old_assignee_ids, ensure_ascii=False),
                    json.dumps(new_assignee_ids, ensure_ascii=False),
                )
            )

    if entries:
        try:
            await activity_repo.create_many(entries)
        except Exception as exc:
            logger.warning(f"Failed to record task activities for {task_id}: {exc}")


async def _dispatch_task_status_notifications(
    workspace_repo: IWorkspaceReader,
    project_repo: IProjectGateway,
    member_repo: IMemberGateway,
    manage_client: IIdentityGateway,
    notification_dispatcher: INotificationGateway,
    workspace_id: str,
    project_id: str,
    task_id: str,
    task_name: str,
    old_status: TaskStatus,
    new_status: TaskStatus,
    actor_id: str,
    actor_name: str,
    actor_avatar: str | None,
    action_url: str,
    assignee_ids: list[str] | None,
) -> None:
    """Unified async dispatcher for status change notifications (personal + workspace room)."""
    try:
        workspace = await workspace_repo.get_by_id(workspace_id)
        if not workspace:
            return

        old_st_label = STATUS_LABELS.get(old_status, old_status.value)
        new_st_label = STATUS_LABELS.get(new_status, new_status.value)

        active_channels: list[str] = []
        if workspace.notify_on_task_status_change:
            active_channels.extend(["website", "web_push"])
        if workspace.notify_task_status_discord:
            active_channels.append("discord")
        if workspace.notify_task_status_zalo:
            active_channels.append("zalo")

        # Single batch query for all workspace members (avoids N+1 get_by_id calls)
        ws_members = await member_repo.list_by_workspace(workspace_id)
        member_map = {m.id: m for m in ws_members}
        target_ids = assignee_ids or []

        # 1. Dispatch personal notifications via ARQ queue
        if active_channels:
            notified_user_ids: set[str] = set()

            for assignee_id in target_ids:
                assignee_member = member_map.get(assignee_id)
                if assignee_member:
                    notified_user_ids.add(str(assignee_member.user_id))
                    await notification_dispatcher.dispatch(
                        NotificationMessage(
                            recipient_user_id=str(assignee_member.user_id),
                            event_type="task_status_changed",
                            title=f"Trạng thái công việc đã đổi sang '{new_st_label}'",
                            content=f"Công việc: {task_name} (cập nhật bởi {actor_name})",
                            action_url=action_url,
                            actor_id=actor_id,
                            actor_name=actor_name,
                            actor_avatar_url=actor_avatar,
                            workspace_id=workspace_id,
                            entity_type="task",
                            entity_id=task_id,
                            channels=active_channels,
                        )
                    )

            for m in ws_members:
                if (
                    m.role == MemberRole.ADMIN
                    and str(m.user_id) not in notified_user_ids
                ):
                    notified_user_ids.add(str(m.user_id))
                    await notification_dispatcher.dispatch(
                        NotificationMessage(
                            recipient_user_id=str(m.user_id),
                            event_type="task_status_changed",
                            title=f"Trạng thái công việc đã đổi sang '{new_st_label}'",
                            content=f"Công việc: {task_name} (cập nhật bởi {actor_name})",
                            action_url=action_url,
                            actor_id=actor_id,
                            actor_name=actor_name,
                            actor_avatar_url=actor_avatar,
                            workspace_id=workspace_id,
                            entity_type="task",
                            entity_id=task_id,
                            channels=active_channels,
                        )
                    )

        # 2. Enqueue workspace room notifications (Discord / Zalo) asynchronously via ARQ worker
        discord_room_id = (
            workspace.discord_room_id
            if workspace.notify_task_status_discord and workspace.discord_room_id
            else None
        )
        zalo_room_id = (
            workspace.zalo_room_id
            if workspace.notify_task_status_zalo and workspace.zalo_room_id
            else None
        )
        if discord_room_id or zalo_room_id:
            project = await project_repo.get_by_id(project_id)
            project_name = project.name if project else "Không xác định"

            user_info_map = await _build_user_info_map(manage_client)
            names = [
                user_info_map[str(member_map[a_id].user_id)]["name"]
                for a_id in target_ids
                if a_id in member_map
                and str(member_map[a_id].user_id) in user_info_map
                and user_info_map[str(member_map[a_id].user_id)].get("name")
            ]
            assignee_name = ", ".join(n for n in names if n) or "Chưa giao"

            base_url = notification_settings.app_url.rstrip("/")
            full_action_url = f"{base_url}{action_url}"

            await notification_dispatcher.dispatch_room(
                RoomNotificationMessage(
                    event_type="task_status_changed",
                    workspace_id=workspace_id,
                    workspace_name=workspace.name,
                    title=task_name,
                    content=f"Trạng thái: {old_st_label} ➔ {new_st_label}",
                    discord_room_id=discord_room_id,
                    zalo_room_id=zalo_room_id,
                    action_url=full_action_url,
                    actor_name=actor_name,
                    project_name=project_name,
                    assignee_name=assignee_name,
                    old_status_label=old_st_label,
                    new_status_label=new_st_label,
                    embed_color=STATUS_COLORS.get(new_status, 0x2563EB),
                    send_zalo_sticker=bool(zalo_room_id),
                )
            )
    except Exception as e:
        logger.warning(
            f"Failed to dispatch status change notification for task {task_id}: {e}"
        )


class CreateTaskUseCase:
    """Create a new task with automatic position calculation and notification."""

    def __init__(
        self,
        task_repo: ITaskRepository,
        member_repo: IMemberGateway,
        manage_client: IIdentityGateway,
        notification_dispatcher: INotificationGateway,
        activity_repo: ITaskActivityRepository | None = None,
    ) -> None:
        self.task_repo = task_repo
        self.member_repo = member_repo
        self.manage_client = manage_client
        self.notification_dispatcher = notification_dispatcher
        self.activity_repo = activity_repo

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
    ) -> TaskResponseDTO:
        member = await self.member_repo.get_member(workspace_id, user_id)
        if not member:
            raise ForbiddenException("Unauthorized.")

        resolved_assignee_ids = (
            list(dict.fromkeys(assignee_ids)) if assignee_ids else []
        )

        validated_assignees: dict[str, MemberEntity] = {}
        for a_id in resolved_assignee_ids:
            a_member = await self.member_repo.get_by_id(a_id)
            if not a_member or a_member.workspace_id != workspace_id:
                raise ForbiddenException(
                    f"Assignee {a_id} does not belong to this workspace."
                )
            validated_assignees[a_id] = a_member

        highest = await self.task_repo.get_highest_position(workspace_id, status)
        new_position = (highest + 1000) if highest is not None else 1000

        task = await self.task_repo.create(
            name=name,
            status=status,
            workspace_id=workspace_id,
            project_id=project_id,
            position=new_position,
            priority=priority,
            labels=labels or [],
            start_date=start_date,
            due_date=due_date,
            assignee_ids=resolved_assignee_ids,
            description=description,
        )

        if self.activity_repo:
            try:
                await self.activity_repo.create_many(
                    [
                        (
                            task.id,
                            task.workspace_id,
                            user_id,
                            "created",
                            None,
                            task.name,
                        )
                    ]
                )
            except Exception as exc:
                logger.warning(f"Failed to record created activity: {exc}")

        logger.info(f"Task created: id={task.id}, assignee_ids={task.assignee_ids}")
        creator_user = await self.manage_client.get_user(user_id)
        creator_name = creator_user.name if creator_user else "Đồng nghiệp"
        creator_avatar = creator_user.avatar_url if creator_user else None
        target_ids = task.assignee_ids or []

        if target_ids:
            for a_id in target_ids:
                assignee_member = validated_assignees.get(
                    a_id
                ) or await self.member_repo.get_by_id(a_id)
                if assignee_member:
                    msg = NotificationMessage(
                        recipient_user_id=str(assignee_member.user_id),
                        event_type="task_assigned",
                        title=f"{creator_name} đã giao việc cho bạn",
                        content=f"Công việc: {task.name}",
                        action_url=f"/workspaces/{task.workspace_id}/tasks/{task.id}",
                        actor_id=user_id,
                        actor_name=creator_name,
                        actor_avatar_url=creator_avatar,
                        workspace_id=task.workspace_id,
                        entity_type="task",
                        entity_id=task.id,
                        channels=["website", "web_push", "zalo", "discord"],
                    )
                    await self.notification_dispatcher.dispatch(msg)
        else:
            ws_members = await self.member_repo.list_by_workspace(workspace_id)
            for m in ws_members:
                if m.role == MemberRole.ADMIN:
                    msg = NotificationMessage(
                        recipient_user_id=str(m.user_id),
                        event_type="task_created",
                        title=f"{creator_name} đã tạo công việc mới",
                        content=f"Công việc: {task.name}",
                        action_url=f"/workspaces/{task.workspace_id}/tasks/{task.id}",
                        actor_id=user_id,
                        actor_name=creator_name,
                        actor_avatar_url=creator_avatar,
                        workspace_id=task.workspace_id,
                        entity_type="task",
                        entity_id=task.id,
                        channels=["website", "web_push", "zalo", "discord"],
                    )
                    await self.notification_dispatcher.dispatch(msg)

        return TaskResponseDTO(
            id=task.id,
            sequence_id=task.sequence_id,
            name=task.name,
            status=task.status,
            priority=task.priority,
            labels=task.labels,
            workspace_id=task.workspace_id,
            project_id=task.project_id,
            assignee_ids=task.assignee_ids,
            position=task.position,
            start_date=task.start_date,
            due_date=task.due_date,
            archived_at=task.archived_at,
            description=task.description,
            created_at=task.created_at,
            updated_at=task.updated_at,
        )


class ListTasksUseCase:
    """List tasks in a workspace populated with project and assignee information."""

    def __init__(
        self,
        task_repo: ITaskRepository,
        member_repo: IMemberGateway,
        project_repo: IProjectGateway,
        manage_client: IIdentityGateway,
    ) -> None:
        self.task_repo = task_repo
        self.member_repo = member_repo
        self.project_repo = project_repo
        self.manage_client = manage_client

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
    ) -> TaskListResponseDTO:
        caller = await self.member_repo.get_member(workspace_id, user_id)
        if not caller:
            raise ForbiddenException("Unauthorized.")

        tasks = await self.task_repo.list_tasks(
            workspace_id=workspace_id,
            project_id=project_id,
            assignee_id=assignee_id,
            assignee_ids=assignee_ids,
            status=status,
            statuses=statuses,
            priorities=priorities,
            labels=labels,
            search=search,
            due_date=due_date,
            include_archived=include_archived,
            archived_only=archived_only,
        )

        if not tasks:
            return TaskListResponseDTO(documents=[], total=0)

        project_ids = list({t.project_id for t in tasks})
        projects = await self.project_repo.get_by_ids(project_ids)
        project_map = {
            p.id: ProjectResponseDTO(
                id=p.id,
                name=p.name,
                identifier=p.identifier,
                workspace_id=p.workspace_id,
                image_url=p.image_url,
                created_at=p.created_at,
                updated_at=p.updated_at,
            )
            for p in projects
        }

        members = await self.member_repo.list_by_workspace(workspace_id)
        member_map = {m.id: m for m in members}
        user_info_map = await _build_user_info_map(self.manage_client)

        populated: list[PopulatedTaskResponseDTO] = []
        for t in tasks:
            proj = project_map.get(t.project_id)
            if not proj:
                continue

            assignees_dtos: list[MemberResponseDTO] = []
            for a_id in t.assignee_ids or []:
                if a_id in member_map:
                    m = member_map[a_id]
                    info = user_info_map.get(m.user_id, {})
                    assignees_dtos.append(
                        MemberResponseDTO(
                            id=m.id,
                            workspace_id=m.workspace_id,
                            user_id=m.user_id,
                            name=info.get("name") or f"User {m.user_id}",
                            email=info.get("email") or "",
                            avatar_url=info.get("avatar_url"),
                            role=m.role,
                            created_at=m.created_at,
                            updated_at=m.updated_at,
                        )
                    )

            populated.append(
                PopulatedTaskResponseDTO(
                    id=t.id,
                    sequence_id=t.sequence_id,
                    identifier=_build_task_identifier(proj.identifier, t.sequence_id),
                    name=t.name,
                    status=t.status,
                    priority=t.priority,
                    labels=t.labels,
                    workspace_id=t.workspace_id,
                    project_id=t.project_id,
                    assignee_ids=t.assignee_ids,
                    position=t.position,
                    start_date=t.start_date,
                    due_date=t.due_date,
                    archived_at=t.archived_at,
                    description=t.description,
                    created_at=t.created_at,
                    updated_at=t.updated_at,
                    project=proj,
                    assignees=assignees_dtos,
                )
            )

        return TaskListResponseDTO(documents=populated, total=len(populated))


class GetTaskUseCase:
    """Get single task populated with project and assignee."""

    def __init__(
        self,
        task_repo: ITaskRepository,
        member_repo: IMemberGateway,
        project_repo: IProjectGateway,
        manage_client: IIdentityGateway,
    ) -> None:
        self.task_repo = task_repo
        self.member_repo = member_repo
        self.project_repo = project_repo
        self.manage_client = manage_client

    async def execute(self, task_id: str, user_id: str) -> PopulatedTaskResponseDTO:
        task = await self.task_repo.get_by_id(task_id)
        if not task:
            raise NotFoundException("Task not found.")

        member = await self.member_repo.get_member(task.workspace_id, user_id)
        if not member:
            raise ForbiddenException("Unauthorized.")

        proj = await self.project_repo.get_by_id(task.project_id)
        if not proj:
            raise NotFoundException("Project not found.")

        target_ids = task.assignee_ids or []
        assignees_dtos: list[MemberResponseDTO] = []

        if target_ids:
            user_info_map = await _build_user_info_map(self.manage_client)
            for a_id in target_ids:
                m = await self.member_repo.get_by_id(a_id)
                if not m:
                    continue
                info = user_info_map.get(str(m.user_id), {})
                if not info:
                    try:
                        u = await self.manage_client.get_user(m.user_id)
                        if u:
                            info = {
                                "name": u.name,
                                "email": u.email,
                                "avatar_url": u.avatar_url,
                            }
                    except Exception:
                        pass

                assignees_dtos.append(
                    MemberResponseDTO(
                        id=m.id,
                        workspace_id=m.workspace_id,
                        user_id=m.user_id,
                        name=info.get("name") or f"User {m.user_id}",
                        email=info.get("email") or "",
                        avatar_url=info.get("avatar_url"),
                        role=m.role,
                        created_at=m.created_at,
                        updated_at=m.updated_at,
                    )
                )

        return PopulatedTaskResponseDTO(
            id=task.id,
            sequence_id=task.sequence_id,
            identifier=_build_task_identifier(proj.identifier, task.sequence_id),
            name=task.name,
            status=task.status,
            priority=task.priority,
            labels=task.labels,
            workspace_id=task.workspace_id,
            project_id=task.project_id,
            assignee_ids=task.assignee_ids,
            position=task.position,
            start_date=task.start_date,
            due_date=task.due_date,
            archived_at=task.archived_at,
            description=task.description,
            created_at=task.created_at,
            updated_at=task.updated_at,
            project=ProjectResponseDTO(
                id=proj.id,
                name=proj.name,
                identifier=proj.identifier,
                workspace_id=proj.workspace_id,
                image_url=proj.image_url,
                created_at=proj.created_at,
                updated_at=proj.updated_at,
            ),
            assignees=assignees_dtos,
        )


class UpdateTaskUseCase:
    """Update task details, record activity history, and dispatch notifications asynchronously."""

    def __init__(
        self,
        task_repo: ITaskRepository,
        member_repo: IMemberGateway,
        workspace_repo: IWorkspaceReader,
        project_repo: IProjectGateway,
        manage_client: IIdentityGateway,
        notification_dispatcher: INotificationGateway,
        activity_repo: ITaskActivityRepository | None = None,
    ) -> None:
        self.task_repo = task_repo
        self.member_repo = member_repo
        self.workspace_repo = workspace_repo
        self.project_repo = project_repo
        self.manage_client = manage_client
        self.notification_dispatcher = notification_dispatcher
        self.activity_repo = activity_repo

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
    ) -> TaskResponseDTO:
        task = await self.task_repo.get_by_id(task_id)
        if not task:
            raise NotFoundException("Task not found.")

        member = await self.member_repo.get_member(task.workspace_id, user_id)
        if not member:
            raise ForbiddenException("Unauthorized.")

        old_status = task.status
        old_name = task.name
        old_priority = task.priority
        old_labels = list(task.labels or [])
        old_start_date = task.start_date
        old_due_date = task.due_date
        old_archived_at = task.archived_at
        old_description = task.description
        old_project_id = task.project_id
        old_assignee_ids = list(task.assignee_ids or [])
        old_assignee_set = set(old_assignee_ids)

        new_assignee_ids_list: list[str] | None = None
        validated_members: dict[str, MemberEntity] = {}
        if assignee_ids is not None:
            new_assignee_ids_list = list(dict.fromkeys(assignee_ids))
            for a_id in new_assignee_ids_list:
                m = await self.member_repo.get_by_id(a_id)
                if not m or m.workspace_id != task.workspace_id:
                    raise ForbiddenException(
                        f"Assignee {a_id} does not belong to this workspace."
                    )
                validated_members[a_id] = m

        archived_at_value: datetime | None = None
        clear_archived_at = False
        if archived is True and old_archived_at is None:
            archived_at_value = datetime.now(UTC)
        elif archived is False:
            clear_archived_at = True

        updated = await self.task_repo.update(
            task_id=task_id,
            name=name,
            status=status,
            priority=priority,
            labels=labels,
            project_id=project_id,
            assignee_ids=new_assignee_ids_list,
            start_date=start_date,
            due_date=due_date,
            clear_due_date=clear_due_date,
            archived_at=archived_at_value,
            clear_archived_at=clear_archived_at,
            description=description,
        )

        await _record_update_activities(
            self.activity_repo,
            task_id=task.id,
            workspace_id=task.workspace_id,
            actor_id=user_id,
            old_name=old_name,
            new_name=updated.name,
            old_status=old_status,
            new_status=updated.status,
            old_priority=old_priority,
            new_priority=updated.priority,
            old_labels=old_labels,
            new_labels=list(updated.labels or []),
            old_start_date=old_start_date,
            new_start_date=updated.start_date,
            old_due_date=old_due_date,
            new_due_date=updated.due_date,
            old_archived_at=old_archived_at,
            new_archived_at=updated.archived_at,
            old_description=old_description,
            new_description=updated.description,
            old_assignee_ids=old_assignee_ids,
            new_assignee_ids=list(updated.assignee_ids or []),
            member_repo=self.member_repo,
            manage_client=self.manage_client,
        )

        # Dispatch notifications asynchronously via ARQ worker
        try:
            actor = await self.manage_client.get_user(user_id)
            actor_name = actor.name if actor else "Đồng nghiệp"
            actor_avatar = actor.avatar_url if actor else None
            action_url = f"/workspaces/{task.workspace_id}/tasks/{task.id}"

            # 1. Assignee diff notifications
            if new_assignee_ids_list is not None:
                new_set = set(new_assignee_ids_list)
                removed = old_assignee_set - new_set
                added = new_set - old_assignee_set

                for r_id in removed:
                    old_assignee_member = validated_members.get(
                        r_id
                    ) or await self.member_repo.get_by_id(r_id)
                    if old_assignee_member:
                        await self.notification_dispatcher.dispatch(
                            NotificationMessage(
                                recipient_user_id=str(old_assignee_member.user_id),
                                event_type="task_unassigned",
                                title=f"{actor_name} đã gỡ bạn khỏi công việc",
                                content=f"Công việc: {updated.name}",
                                action_url=action_url,
                                actor_id=user_id,
                                actor_name=actor_name,
                                actor_avatar_url=actor_avatar,
                                workspace_id=task.workspace_id,
                                entity_type="task",
                                entity_id=task.id,
                            )
                        )

                for a_id in added:
                    new_assignee_member = validated_members.get(
                        a_id
                    ) or await self.member_repo.get_by_id(a_id)
                    if new_assignee_member:
                        await self.notification_dispatcher.dispatch(
                            NotificationMessage(
                                recipient_user_id=str(new_assignee_member.user_id),
                                event_type="task_assigned",
                                title=f"{actor_name} đã giao việc cho bạn",
                                content=f"Công việc: {updated.name}",
                                action_url=action_url,
                                actor_id=user_id,
                                actor_name=actor_name,
                                actor_avatar_url=actor_avatar,
                                workspace_id=task.workspace_id,
                                entity_type="task",
                                entity_id=task.id,
                            )
                        )

            # 2. Status change notifications (personal + room via worker)
            if status is not None and status != old_status:
                await _dispatch_task_status_notifications(
                    workspace_repo=self.workspace_repo,
                    project_repo=self.project_repo,
                    member_repo=self.member_repo,
                    manage_client=self.manage_client,
                    notification_dispatcher=self.notification_dispatcher,
                    workspace_id=task.workspace_id,
                    project_id=updated.project_id,
                    task_id=task.id,
                    task_name=updated.name,
                    old_status=old_status,
                    new_status=status,
                    actor_id=user_id,
                    actor_name=actor_name,
                    actor_avatar=actor_avatar,
                    action_url=action_url,
                    assignee_ids=updated.assignee_ids,
                )

            # 3. Field edits notifications
            edit_changes: list[str] = []
            if name is not None and name.strip() != old_name.strip():
                edit_changes.append(f"tên thành '{name}'")
            if priority is not None and priority != old_priority:
                p_labels = {
                    TaskPriority.LOW: "Thấp",
                    TaskPriority.MEDIUM: "Trung bình",
                    TaskPriority.HIGH: "Cao",
                    TaskPriority.URGENT: "Khẩn cấp",
                }
                edit_changes.append(
                    f"mức độ ưu tiên thành '{p_labels.get(priority, priority.value)}'"
                )
            if clear_due_date and old_due_date is not None:
                edit_changes.append("xóa hạn chót")
            elif due_date is not None and due_date != old_due_date:
                formatted_date = due_date.strftime("%d/%m/%Y %H:%M")
                edit_changes.append(f"hạn chót thành {formatted_date}")
            if (
                description is not None
                and (description or "").strip() != (old_description or "").strip()
            ):
                edit_changes.append("nội dung mô tả")
            if labels is not None and sorted(labels) != sorted(old_labels):
                edit_changes.append("nhãn")
            if project_id is not None and project_id != old_project_id:
                edit_changes.append("dự án")

            if edit_changes:
                edit_summary = ", ".join(edit_changes)
                target_user_ids: set[str] = set()

                ws_members = await self.member_repo.list_by_workspace(task.workspace_id)
                ws_member_map = {wm.id: wm for wm in ws_members}

                for a_id in updated.assignee_ids or []:
                    assignee_m = ws_member_map.get(a_id) or validated_members.get(a_id)
                    if assignee_m:
                        target_user_ids.add(str(assignee_m.user_id))

                for wm in ws_members:
                    if wm.role == MemberRole.ADMIN:
                        target_user_ids.add(str(wm.user_id))

                for r_uid in target_user_ids:
                    await self.notification_dispatcher.dispatch(
                        NotificationMessage(
                            recipient_user_id=r_uid,
                            event_type="task_updated",
                            title=f"{actor_name} đã chỉnh sửa công việc '{updated.name}'",
                            content=f"Đã cập nhật: {edit_summary}.",
                            action_url=action_url,
                            actor_id=user_id,
                            actor_name=actor_name,
                            actor_avatar_url=actor_avatar,
                            workspace_id=task.workspace_id,
                            entity_type="task",
                            entity_id=task.id,
                            channels=["website", "web_push"],
                        )
                    )

                ws_obj = await self.workspace_repo.get_by_id(task.workspace_id)
                if ws_obj and ws_obj.notify_task_status_zalo and ws_obj.zalo_room_id:
                    await self.notification_dispatcher.dispatch_room(
                        RoomNotificationMessage(
                            event_type="task_updated",
                            workspace_id=task.workspace_id,
                            workspace_name=ws_obj.name,
                            title=updated.name,
                            content=(
                                f"📝 [Meetly] {actor_name} đã cập nhật công việc '{updated.name}':\n"
                                f"• Thay đổi: {edit_summary}"
                            ),
                            zalo_room_id=ws_obj.zalo_room_id,
                            actor_name=actor_name,
                        )
                    )
        except Exception as e:
            logger.warning(f"Failed to dispatch update task notifications: {e}")

        return TaskResponseDTO(
            id=updated.id,
            sequence_id=updated.sequence_id,
            name=updated.name,
            status=updated.status,
            priority=updated.priority,
            labels=updated.labels,
            workspace_id=updated.workspace_id,
            project_id=updated.project_id,
            assignee_ids=updated.assignee_ids,
            position=updated.position,
            start_date=updated.start_date,
            due_date=updated.due_date,
            archived_at=updated.archived_at,
            description=updated.description,
            created_at=updated.created_at,
            updated_at=updated.updated_at,
        )


class BulkUpdateTasksUseCase:
    """Bulk update tasks positions and statuses."""

    def __init__(
        self,
        task_repo: ITaskRepository,
        member_repo: IMemberGateway,
        workspace_repo: IWorkspaceReader,
        project_repo: IProjectGateway,
        manage_client: IIdentityGateway,
        notification_dispatcher: INotificationGateway,
        activity_repo: ITaskActivityRepository | None = None,
    ) -> None:
        self.task_repo = task_repo
        self.member_repo = member_repo
        self.workspace_repo = workspace_repo
        self.project_repo = project_repo
        self.manage_client = manage_client
        self.notification_dispatcher = notification_dispatcher
        self.activity_repo = activity_repo

    async def execute(
        self,
        items: list[TaskBulkItemDTO],
        user_id: str,
    ) -> list[TaskResponseDTO]:
        if not items:
            return []

        updates: list[tuple[str, TaskStatus, int]] = []
        workspace_id: str | None = None
        status_changed_tasks: list[tuple[Any, TaskStatus]] = []

        for item in items:
            t = await self.task_repo.get_by_id(item.id)
            if not t:
                continue
            if workspace_id is None:
                workspace_id = t.workspace_id
                member = await self.member_repo.get_member(workspace_id, user_id)
                if not member:
                    raise ForbiddenException("Unauthorized.")
            elif t.workspace_id != workspace_id:
                raise BadRequestException(
                    "All tasks must belong to the same workspace."
                )
            if t.status != item.status:
                status_changed_tasks.append((t, item.status))
            updates.append((item.id, item.status, item.position))

        updated_tasks = await self.task_repo.bulk_update_positions(updates)

        if status_changed_tasks and workspace_id:
            if self.activity_repo:
                try:
                    await self.activity_repo.create_many(
                        [
                            (
                                orig_task.id,
                                orig_task.workspace_id,
                                user_id,
                                "status",
                                orig_task.status.value,
                                new_st.value,
                            )
                            for orig_task, new_st in status_changed_tasks
                        ]
                    )
                except Exception as exc:
                    logger.warning(f"Failed to record bulk status activities: {exc}")

            try:
                actor = await self.manage_client.get_user(user_id)
                actor_name = actor.name if actor else "Đồng nghiệp"
                actor_avatar = actor.avatar_url if actor else None
                for orig_task, new_st in status_changed_tasks:
                    await _dispatch_task_status_notifications(
                        workspace_repo=self.workspace_repo,
                        project_repo=self.project_repo,
                        member_repo=self.member_repo,
                        manage_client=self.manage_client,
                        notification_dispatcher=self.notification_dispatcher,
                        workspace_id=orig_task.workspace_id,
                        project_id=orig_task.project_id,
                        task_id=orig_task.id,
                        task_name=orig_task.name,
                        old_status=orig_task.status,
                        new_status=new_st,
                        actor_id=user_id,
                        actor_name=actor_name,
                        actor_avatar=actor_avatar,
                        action_url=f"/workspaces/{orig_task.workspace_id}/tasks/{orig_task.id}",
                        assignee_ids=orig_task.assignee_ids,
                    )
            except Exception as e:
                logger.warning(
                    f"Failed to dispatch bulk update task notifications: {e}"
                )

        return [
            TaskResponseDTO(
                id=t.id,
                sequence_id=t.sequence_id,
                name=t.name,
                status=t.status,
                priority=t.priority,
                labels=t.labels,
                workspace_id=t.workspace_id,
                project_id=t.project_id,
                assignee_ids=t.assignee_ids,
                position=t.position,
                start_date=t.start_date,
                due_date=t.due_date,
                archived_at=t.archived_at,
                description=t.description,
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
            for t in updated_tasks
        ]


class DeleteTaskUseCase:
    """Delete task."""

    def __init__(
        self,
        task_repo: ITaskRepository,
        member_repo: IMemberGateway,
    ) -> None:
        self.task_repo = task_repo
        self.member_repo = member_repo

    async def execute(self, task_id: str, user_id: str) -> None:
        task = await self.task_repo.get_by_id(task_id)
        if not task:
            raise NotFoundException("Task not found.")

        member = await self.member_repo.get_member(task.workspace_id, user_id)
        if not member:
            raise ForbiddenException("Unauthorized.")

        await self.task_repo.delete(task_id)


class ListMyGlobalTasksUseCase:
    """List all tasks assigned to the current user across all workspaces they belong to."""

    def __init__(
        self,
        task_repo: ITaskRepository,
        member_repo: IMemberGateway,
        workspace_repo: IWorkspaceReader,
        project_repo: IProjectGateway,
        manage_client: IIdentityGateway,
    ) -> None:
        self.task_repo = task_repo
        self.member_repo = member_repo
        self.workspace_repo = workspace_repo
        self.project_repo = project_repo
        self.manage_client = manage_client

    async def execute(
        self,
        user_id: str,
        status: TaskStatus | None = None,
        statuses: Sequence[TaskStatus] | None = None,
        priorities: Sequence[TaskPriority] | None = None,
        labels: Sequence[str] | None = None,
        search: str | None = None,
        due_date: datetime | None = None,
        include_archived: bool = False,
    ) -> TaskListResponseDTO:
        user_memberships = await self.member_repo.list_by_user(user_id)
        if not user_memberships:
            return TaskListResponseDTO(documents=[], total=0)

        workspace_ids = [m.workspace_id for m in user_memberships]
        user_member_ids = [m.id for m in user_memberships]

        tasks = await self.task_repo.list_by_workspace_ids(
            workspace_ids=workspace_ids,
            assignee_ids=user_member_ids,
            status=status,
            statuses=statuses,
            priorities=priorities,
            labels=labels,
            search=search,
            due_date=due_date,
            include_archived=include_archived,
        )

        if not tasks:
            return TaskListResponseDTO(documents=[], total=0)

        project_ids = list({t.project_id for t in tasks})
        projects = await self.project_repo.get_by_ids(project_ids)
        project_map = {
            p.id: ProjectResponseDTO(
                id=p.id,
                name=p.name,
                identifier=p.identifier,
                workspace_id=p.workspace_id,
                image_url=p.image_url,
                created_at=p.created_at,
                updated_at=p.updated_at,
            )
            for p in projects
        }

        task_ws_ids = list({t.workspace_id for t in tasks})
        workspaces = await self.workspace_repo.get_by_ids(task_ws_ids)
        workspace_map = {
            w.id: WorkspaceInfoResponseDTO(
                id=w.id,
                name=w.name,
                image_url=w.image_url,
            )
            for w in workspaces
        }

        # Batch fetch workspace members instead of per-assignee N+1 queries
        member_map = {m.id: m for m in user_memberships}
        for ws_id in task_ws_ids:
            ws_members = await self.member_repo.list_by_workspace(ws_id)
            for wm in ws_members:
                member_map[wm.id] = wm

        user_info_map = await _build_user_info_map(self.manage_client)

        populated: list[PopulatedTaskResponseDTO] = []
        for t in tasks:
            proj_dto = project_map.get(
                t.project_id,
                ProjectResponseDTO(
                    id=t.project_id,
                    name="Unknown Project",
                    identifier="PRJ",
                    workspace_id=t.workspace_id,
                    image_url=None,
                    created_at=t.created_at,
                    updated_at=t.updated_at,
                ),
            )

            assignees_dtos: list[MemberResponseDTO] = []
            for a_id in t.assignee_ids or []:
                if a_id in member_map:
                    m = member_map[a_id]
                    u_info = user_info_map.get(m.user_id, {})
                    assignees_dtos.append(
                        MemberResponseDTO(
                            id=m.id,
                            workspace_id=m.workspace_id,
                            user_id=m.user_id,
                            role=m.role,
                            name=u_info.get("name") or "User",
                            email=u_info.get("email") or "",
                            avatar_url=u_info.get("avatar_url"),
                            created_at=m.created_at,
                            updated_at=m.updated_at,
                        )
                    )

            ws_dto = workspace_map.get(t.workspace_id)

            populated.append(
                PopulatedTaskResponseDTO(
                    id=t.id,
                    sequence_id=t.sequence_id,
                    identifier=_build_task_identifier(
                        proj_dto.identifier, t.sequence_id
                    ),
                    name=t.name,
                    status=t.status,
                    priority=t.priority,
                    labels=t.labels,
                    workspace_id=t.workspace_id,
                    project_id=t.project_id,
                    assignee_ids=t.assignee_ids,
                    position=t.position,
                    start_date=t.start_date,
                    due_date=t.due_date,
                    archived_at=t.archived_at,
                    description=t.description,
                    created_at=t.created_at,
                    updated_at=t.updated_at,
                    project=proj_dto,
                    assignees=assignees_dtos,
                    workspace=ws_dto,
                )
            )

        return TaskListResponseDTO(documents=populated, total=len(populated))
