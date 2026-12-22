from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from modules.identity.contracts import IIdentityGateway, UserProfileDetailDTO
from modules.members.contracts import IMemberGateway, MemberEntity, MemberRole
from modules.notifications.contracts import (
    INotificationGateway,
    RoomNotificationMessage,
)
from modules.projects.contracts import IProjectGateway
from modules.tasks.contracts import TaskStatus
from modules.tasks.use_cases.task_use_cases import (
    _dispatch_task_status_notifications,
)
from modules.workspaces.contracts import IWorkspaceReader, WorkspaceEntity

FIXED_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


@pytest.mark.asyncio
async def test_dispatch_when_all_notifications_enabled() -> None:
    # Arrange
    workspace_repo = AsyncMock(spec=IWorkspaceReader)
    project_repo = AsyncMock(spec=IProjectGateway)
    member_repo = AsyncMock(spec=IMemberGateway)
    manage_client = AsyncMock(spec=IIdentityGateway)
    notification_dispatcher = AsyncMock(spec=INotificationGateway)

    now = FIXED_NOW
    workspace = WorkspaceEntity(
        id="ws_1",
        name="Phòng Kỹ Thuật",
        owner_id="admin_1",
        invite_code="INV123",
        image_url=None,
        created_at=now,
        updated_at=now,
        discord_room_id="discord_room_999",
        zalo_room_id="zalo_group_888",
        notify_on_task_status_change=True,
        notify_task_status_discord=True,
        notify_task_status_zalo=True,
    )
    workspace_repo.get_by_id.return_value = workspace
    project_repo.get_by_id.return_value = None

    assignee_member = MemberEntity(
        id="mem_assignee",
        workspace_id="ws_1",
        user_id="user_assignee",
        role=MemberRole.MEMBER,
        created_at=now,
        updated_at=now,
    )
    admin_member = MemberEntity(
        id="mem_admin",
        workspace_id="ws_1",
        user_id="user_admin",
        role=MemberRole.ADMIN,
        created_at=now,
        updated_at=now,
    )
    actor_member = MemberEntity(
        id="mem_actor",
        workspace_id="ws_1",
        user_id="user_actor",
        role=MemberRole.MEMBER,
        created_at=now,
        updated_at=now,
    )

    member_repo.get_by_id.return_value = assignee_member
    member_repo.list_by_workspace.return_value = [
        assignee_member,
        admin_member,
        actor_member,
    ]

    manage_client.get_user.return_value = UserProfileDetailDTO(
        id=1,
        name="Assignee Name",
        email="assignee@example.com",
    )

    # Act
    await _dispatch_task_status_notifications(
        workspace_repo=workspace_repo,
        project_repo=project_repo,
        member_repo=member_repo,
        manage_client=manage_client,
        notification_dispatcher=notification_dispatcher,
        workspace_id="ws_1",
        project_id="proj_1",
        task_id="task_1",
        task_name="Triển khai tính năng mới",
        old_status=TaskStatus.IN_PROGRESS,
        new_status=TaskStatus.DONE,
        actor_id="user_actor",
        actor_name="Actor User",
        actor_avatar=None,
        action_url="/workspaces/ws_1/tasks/task_1",
        assignee_ids=["mem_assignee"],
    )

    # Assert
    # 1. Check dispatch calls: Should dispatch to Assignee and Admin (not actor)
    assert notification_dispatcher.dispatch.await_count == 2
    dispatched_messages = [
        call.args[0] for call in notification_dispatcher.dispatch.await_args_list
    ]
    recipient_ids = {msg.recipient_user_id for msg in dispatched_messages}
    assert recipient_ids == {"user_assignee", "user_admin"}

    for msg in dispatched_messages:
        assert msg.channels == ["website", "web_push", "discord", "zalo"]
        assert "Done" in msg.title

    # 2. Check room notification was dispatched with both Discord and Zalo rooms
    notification_dispatcher.dispatch_room.assert_awaited_once()
    room_msg = notification_dispatcher.dispatch_room.await_args.args[0]
    assert isinstance(room_msg, RoomNotificationMessage)
    assert room_msg.discord_room_id == "discord_room_999"
    assert room_msg.zalo_room_id == "zalo_group_888"


@pytest.mark.asyncio
async def test_dispatch_when_all_notifications_disabled() -> None:
    # Arrange: All toggles False
    workspace_repo = AsyncMock(spec=IWorkspaceReader)
    project_repo = AsyncMock(spec=IProjectGateway)
    member_repo = AsyncMock(spec=IMemberGateway)
    manage_client = AsyncMock(spec=IIdentityGateway)
    notification_dispatcher = AsyncMock(spec=INotificationGateway)

    now = FIXED_NOW
    workspace = WorkspaceEntity(
        id="ws_1",
        name="Phòng Kỹ Thuật",
        owner_id="admin_1",
        invite_code="INV123",
        image_url=None,
        created_at=now,
        updated_at=now,
        discord_room_id="discord_room_999",
        zalo_room_id="zalo_group_888",
        notify_on_task_status_change=False,  # Disabled
        notify_task_status_discord=False,  # Disabled
        notify_task_status_zalo=False,  # Disabled
    )
    workspace_repo.get_by_id.return_value = workspace

    # Act
    await _dispatch_task_status_notifications(
        workspace_repo=workspace_repo,
        project_repo=project_repo,
        member_repo=member_repo,
        manage_client=manage_client,
        notification_dispatcher=notification_dispatcher,
        workspace_id="ws_1",
        project_id="proj_1",
        task_id="task_1",
        task_name="Task Disabled",
        old_status=TaskStatus.TODO,
        new_status=TaskStatus.IN_PROGRESS,
        actor_id="user_actor",
        actor_name="Actor",
        actor_avatar=None,
        action_url="/task/1",
        assignee_ids=["mem_1"],
    )

    # Assert
    notification_dispatcher.dispatch.assert_not_awaited()
    notification_dispatcher.dispatch_room.assert_not_awaited()


@pytest.mark.asyncio
async def test_dispatch_when_only_discord_enabled() -> None:
    # Arrange: Only Discord enabled, in-app and Zalo disabled
    workspace_repo = AsyncMock(spec=IWorkspaceReader)
    project_repo = AsyncMock(spec=IProjectGateway)
    member_repo = AsyncMock(spec=IMemberGateway)
    manage_client = AsyncMock(spec=IIdentityGateway)
    notification_dispatcher = AsyncMock(spec=INotificationGateway)

    now = FIXED_NOW
    workspace = WorkspaceEntity(
        id="ws_1",
        name="Phòng Kỹ Thuật",
        owner_id="admin_1",
        invite_code="INV123",
        image_url=None,
        created_at=now,
        updated_at=now,
        discord_room_id="discord_room_999",
        zalo_room_id="zalo_group_888",
        notify_on_task_status_change=False,  # Disabled
        notify_task_status_discord=True,  # Enabled
        notify_task_status_zalo=False,  # Disabled
    )
    workspace_repo.get_by_id.return_value = workspace
    project_repo.get_by_id.return_value = None

    assignee_member = MemberEntity(
        id="mem_assignee",
        workspace_id="ws_1",
        user_id="user_assignee",
        role=MemberRole.MEMBER,
        created_at=now,
        updated_at=now,
    )
    member_repo.get_by_id.return_value = assignee_member
    member_repo.list_by_workspace.return_value = [assignee_member]
    manage_client.get_user.return_value = UserProfileDetailDTO(
        id=1,
        name="Assignee",
        email="a@example.com",
    )

    # Act
    await _dispatch_task_status_notifications(
        workspace_repo=workspace_repo,
        project_repo=project_repo,
        member_repo=member_repo,
        manage_client=manage_client,
        notification_dispatcher=notification_dispatcher,
        workspace_id="ws_1",
        project_id="proj_1",
        task_id="task_1",
        task_name="Discord Only Task",
        old_status=TaskStatus.TODO,
        new_status=TaskStatus.DONE,
        actor_id="user_actor",
        actor_name="Actor",
        actor_avatar=None,
        action_url="/tasks/1",
        assignee_ids=["mem_assignee"],
    )

    # Assert:
    # 1. Dispatched messages have channels=["discord"]
    assert notification_dispatcher.dispatch.await_count == 1
    msg = notification_dispatcher.dispatch.await_args.args[0]
    assert msg.channels == ["discord"]

    # 2. Room notification has Discord enabled and Zalo disabled
    notification_dispatcher.dispatch_room.assert_awaited_once()
    room_msg = notification_dispatcher.dispatch_room.await_args.args[0]
    assert isinstance(room_msg, RoomNotificationMessage)
    assert room_msg.discord_room_id == "discord_room_999"
    assert room_msg.zalo_room_id is None


@pytest.mark.asyncio
async def test_bulk_update_tasks_mixed_workspaces_rejected() -> None:
    from core.exceptions import BadRequestException
    from modules.tasks.contracts import TaskEntity, TaskPriority
    from modules.tasks.dtos.task_dtos import TaskBulkItemDTO
    from modules.tasks.use_cases.task_use_cases import BulkUpdateTasksUseCase

    task_repo = AsyncMock()
    member_repo = AsyncMock()
    workspace_repo = AsyncMock()
    project_repo = AsyncMock()
    manage_client = AsyncMock()
    notification_dispatcher = AsyncMock()

    use_case = BulkUpdateTasksUseCase(
        task_repo=task_repo,
        member_repo=member_repo,
        workspace_repo=workspace_repo,
        project_repo=project_repo,
        manage_client=manage_client,
        notification_dispatcher=notification_dispatcher,
    )

    now = FIXED_NOW
    # Task 1 in ws_1
    t1 = TaskEntity(
        id="t1",
        name="Task 1",
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM,
        labels=[],
        workspace_id="ws_1",
        project_id="p1",
        assignee_ids=[],
        position=1000,
        due_date=None,
        description=None,
        created_at=now,
        updated_at=now,
    )
    # Task 2 in ws_2 (different workspace)
    t2 = TaskEntity(
        id="t2",
        name="Task 2",
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM,
        labels=[],
        workspace_id="ws_2",
        project_id="p2",
        assignee_ids=[],
        position=2000,
        due_date=None,
        description=None,
        created_at=now,
        updated_at=now,
    )

    task_repo.get_by_id.side_effect = lambda tid: t1 if tid == "t1" else t2
    member_repo.get_member.return_value = MemberEntity(
        id="m1",
        workspace_id="ws_1",
        user_id="user_1",
        role=MemberRole.MEMBER,
        created_at=now,
        updated_at=now,
    )

    items = [
        TaskBulkItemDTO.model_validate(
            {"$id": "t1", "status": TaskStatus.IN_PROGRESS, "position": 1000}
        ),
        TaskBulkItemDTO.model_validate(
            {"$id": "t2", "status": TaskStatus.IN_PROGRESS, "position": 2000}
        ),
    ]

    with pytest.raises(
        BadRequestException, match="All tasks must belong to the same workspace"
    ):
        await use_case.execute(items=items, user_id="user_1")


def test_workspace_response_dto_from_entity_preserves_settings() -> None:
    from modules.workspaces.contracts import WorkspaceResponseDTO

    now = FIXED_NOW
    entity = WorkspaceEntity(
        id="ws_test",
        name="Test WS",
        owner_id="owner_1",
        invite_code="CODE12",
        image_url=None,
        created_at=now,
        updated_at=now,
        discord_room_id="room_disc",
        zalo_room_id="room_zalo",
        notify_on_task_status_change=False,
        notify_task_status_discord=False,
        notify_task_status_zalo=False,
    )

    dto = WorkspaceResponseDTO.from_entity(entity)
    assert dto.id == "ws_test"
    assert dto.notify_on_task_status_change is False
    assert dto.notify_task_status_discord is False
    assert dto.notify_task_status_zalo is False
    assert dto.zalo_room_id == "room_zalo"
