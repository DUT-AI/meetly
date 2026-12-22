from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from apps.api.main import AppCORSMiddleware
from apps.api.routers.tasks import _parse_due_date
from core.config import settings as app_settings
from core.config.auth import INSECURE_DEFAULT_JWT_SECRET, AuthSettings
from core.exceptions import BadRequestException, ForbiddenException
from modules.members.domain.entities import MemberEntity
from modules.members.domain.enums import MemberRole
from modules.notifications.domain.entities import RoomNotificationMessage
from modules.notifications.use_cases.send_room_notification import (
    SendRoomNotificationUseCase,
)
from modules.projects.domain.entities import ProjectEntity
from modules.tasks.domain.entities import TaskEntity
from modules.tasks.domain.enums import TaskPriority, TaskStatus
from modules.tasks.use_cases.task_use_cases import (
    DeleteTaskUseCase,
    ListMyGlobalTasksUseCase,
    UpdateTaskUseCase,
)


class TestSecurityHardening:
    """Verify CORS production restrictions and fail-fast JWT secret validation."""

    def test_cors_blocks_wildcards_in_production(self) -> None:
        async def dummy_app(scope, receive, send):  # pragma: no cover
            return None

        allowed_origin = app_settings.cors_origin_list[0]
        ext_scheme, http_scheme = "chrome-extension", "http"
        ext_origin = f"{ext_scheme}://abcdef"
        lan_origin = f"{http_scheme}://192.168.1.50:3000"
        local_origin = f"{http_scheme}://localhost:3000"

        middleware = AppCORSMiddleware(
            dummy_app,
            allow_origins=[allowed_origin],
            allow_credentials=True,
        )

        with patch("apps.api.main.settings") as mock_settings:
            mock_settings.is_production = True
            assert middleware.is_allowed_origin(allowed_origin) is True
            assert middleware.is_allowed_origin(ext_origin) is False
            assert middleware.is_allowed_origin(lan_origin) is False
            if local_origin != allowed_origin:
                assert middleware.is_allowed_origin(local_origin) is False

    def test_cors_allows_local_and_extension_in_dev(self) -> None:
        async def dummy_app(scope, receive, send):  # pragma: no cover
            return None

        ext_scheme, http_scheme = "chrome-extension", "http"
        ext_origin = f"{ext_scheme}://abcdef"
        local_origin = f"{http_scheme}://localhost:3000"

        middleware = AppCORSMiddleware(
            dummy_app,
            allow_origins=[],
            allow_credentials=True,
        )

        with patch("apps.api.main.settings") as mock_settings:
            mock_settings.is_production = False
            assert middleware.is_allowed_origin(ext_origin) is True
            assert middleware.is_allowed_origin(local_origin) is True

    def test_auth_settings_fails_fast_in_production_with_default_secret(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("APP_ENV", "production")
        with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
            AuthSettings(jwt_secret_key=INSECURE_DEFAULT_JWT_SECRET)

    def test_auth_settings_accepts_strong_secret_in_production(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("APP_ENV", "production")
        cfg = AuthSettings(
            jwt_secret_key="super-strong-prod-secret-key-at-least-32-chars",
            auth_cookie_secure=True,
        )
        assert cfg.jwt_secret_key.startswith("super-strong")


class TestTaskBugFixesAndHardening:
    """Verify ListMyGlobalTasksUseCase filtering, due_date validation, authz, and async room dispatch."""

    def test_parse_due_date_rejects_invalid_string(self) -> None:
        with pytest.raises(BadRequestException):
            _parse_due_date("not-a-valid-date")

        parsed = _parse_due_date("2026-12-25T10:00:00Z")
        assert parsed is not None
        assert parsed.year == 2026

        assert _parse_due_date(None) is None
        assert _parse_due_date("") is None

    @pytest.mark.asyncio
    async def test_list_my_global_tasks_filters_by_user_member_ids(self) -> None:
        now = datetime.now(UTC)
        task_repo = AsyncMock()
        member_repo = AsyncMock()
        workspace_repo = AsyncMock()
        project_repo = AsyncMock()
        manage_client = AsyncMock()

        member_repo.list_by_user.return_value = [
            MemberEntity(
                id="mem_1",
                workspace_id="ws_1",
                user_id="user_42",
                role=MemberRole.MEMBER,
                created_at=now,
                updated_at=now,
            ),
            MemberEntity(
                id="mem_2",
                workspace_id="ws_2",
                user_id="user_42",
                role=MemberRole.ADMIN,
                created_at=now,
                updated_at=now,
            ),
        ]
        task_repo.list_by_workspace_ids.return_value = []

        use_case = ListMyGlobalTasksUseCase(
            task_repo=task_repo,
            member_repo=member_repo,
            workspace_repo=workspace_repo,
            project_repo=project_repo,
            manage_client=manage_client,
        )

        result = await use_case.execute(user_id="user_42")
        assert result.total == 0

        task_repo.list_by_workspace_ids.assert_awaited_once_with(
            workspace_ids=["ws_1", "ws_2"],
            assignee_ids=["mem_1", "mem_2"],
            status=None,
            statuses=None,
            priorities=None,
            labels=None,
            search=None,
            due_date=None,
            include_archived=False,
        )

    @pytest.mark.asyncio
    async def test_delete_task_rejects_non_workspace_member(self) -> None:
        now = datetime.now(UTC)
        task_repo = AsyncMock()
        member_repo = AsyncMock()

        task_repo.get_by_id.return_value = TaskEntity(
            id="task_1",
            name="Secret Task",
            status=TaskStatus.TODO,
            priority=TaskPriority.MEDIUM,
            labels=[],
            workspace_id="ws_1",
            project_id="prj_1",
            assignee_ids=[],
            position=1000,
            due_date=None,
            description=None,
            created_at=now,
            updated_at=now,
        )
        member_repo.get_member.return_value = None

        use_case = DeleteTaskUseCase(task_repo=task_repo, member_repo=member_repo)
        with pytest.raises(ForbiddenException):
            await use_case.execute(task_id="task_1", user_id="outsider_user")
        task_repo.delete.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_update_task_enqueues_room_notification_via_dispatcher(self) -> None:
        now = datetime.now(UTC)
        task_repo = AsyncMock()
        member_repo = AsyncMock()
        workspace_repo = AsyncMock()
        project_repo = AsyncMock()
        manage_client = AsyncMock()
        notification_dispatcher = AsyncMock()

        task_repo.get_by_id.return_value = TaskEntity(
            id="task_10",
            name="Old Name",
            status=TaskStatus.TODO,
            priority=TaskPriority.MEDIUM,
            labels=[],
            workspace_id="ws_1",
            project_id="prj_1",
            assignee_ids=["mem_1"],
            position=1000,
            due_date=None,
            description=None,
            created_at=now,
            updated_at=now,
        )
        task_repo.update.return_value = TaskEntity(
            id="task_10",
            name="New Name",
            status=TaskStatus.IN_PROGRESS,
            priority=TaskPriority.MEDIUM,
            labels=[],
            workspace_id="ws_1",
            project_id="prj_1",
            assignee_ids=["mem_1"],
            position=1000,
            due_date=None,
            description=None,
            created_at=now,
            updated_at=now,
        )
        member_repo.get_member.return_value = MemberEntity(
            id="mem_1",
            workspace_id="ws_1",
            user_id="user_1",
            role=MemberRole.ADMIN,
            created_at=now,
            updated_at=now,
        )
        member_repo.list_by_workspace.return_value = [
            MemberEntity(
                id="mem_1",
                workspace_id="ws_1",
                user_id="user_1",
                role=MemberRole.ADMIN,
                created_at=now,
                updated_at=now,
            )
        ]

        ws_mock = MagicMock()
        ws_mock.name = "Engineering"
        ws_mock.notify_on_task_status_change = True
        ws_mock.notify_task_status_discord = True
        ws_mock.discord_room_id = "discord_123"
        ws_mock.notify_task_status_zalo = True
        ws_mock.zalo_room_id = "zalo_456"
        workspace_repo.get_by_id.return_value = ws_mock

        project_repo.get_by_id.return_value = ProjectEntity(
            id="prj_1",
            name="Core API",
            workspace_id="ws_1",
            image_url=None,
            created_at=now,
            updated_at=now,
        )
        actor_mock = MagicMock()
        actor_mock.name = "Lead"
        actor_mock.avatar_url = None
        manage_client.get_user.return_value = actor_mock
        manage_client.list_users.return_value = []

        use_case = UpdateTaskUseCase(
            task_repo=task_repo,
            member_repo=member_repo,
            workspace_repo=workspace_repo,
            project_repo=project_repo,
            manage_client=manage_client,
            notification_dispatcher=notification_dispatcher,
        )

        await use_case.execute(
            task_id="task_10",
            user_id="user_1",
            name="New Name",
            status=TaskStatus.IN_PROGRESS,
        )

        assert notification_dispatcher.dispatch_room.await_count == 2
        room_msgs = [
            call.args[0]
            for call in notification_dispatcher.dispatch_room.await_args_list
        ]
        assert any(
            isinstance(m, RoomNotificationMessage)
            and m.event_type == "task_status_changed"
            and m.discord_room_id == "discord_123"
            and m.zalo_room_id == "zalo_456"
            for m in room_msgs
        )
        assert any(
            isinstance(m, RoomNotificationMessage)
            and m.event_type == "task_updated"
            and m.zalo_room_id == "zalo_456"
            for m in room_msgs
        )

    @pytest.mark.asyncio
    async def test_send_room_notification_uses_correct_zalo_text_param(self) -> None:
        discord_service = AsyncMock()
        zalo_client = AsyncMock()
        uc = SendRoomNotificationUseCase(
            discord_service=discord_service,
            zalo_client=zalo_client,
        )

        await uc.execute(
            RoomNotificationMessage(
                event_type="task_updated",
                workspace_id="ws_1",
                workspace_name="Engineering",
                title="Fix bug",
                content="📝 [Meetly] Lead đã cập nhật công việc 'Fix bug'",
                discord_room_id="discord_123",
                zalo_room_id="zalo_456",
            )
        )

        discord_service.send_message_to_channel.assert_awaited_once()
        zalo_client.send_message.assert_awaited_once_with(
            chat_id="zalo_456",
            text="📝 [Meetly] Lead đã cập nhật công việc 'Fix bug'",
        )
