from dataclasses import dataclass
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from modules.mcp.domain.entities import McpAuditEntryEntity
from modules.mcp.domain.enums import McpAuditStatus, McpErrorCode
from modules.mcp.domain.interfaces import IMcpAuditRepository
from modules.mcp.dtos.tool_dtos import (
    McpBatchTaskItemDTO,
    McpCreateTaskInputDTO,
    McpCreateTasksBatchInputDTO,
    McpListMembersInputDTO,
    McpListProjectsInputDTO,
    McpSearchTasksInputDTO,
)
from modules.mcp.use_cases.tool_use_cases import (
    McpContextUseCases,
    McpCreateTasksBatchUseCase,
    McpCreateTaskUseCase,
    McpSearchTasksUseCase,
    McpToolError,
)
from modules.members.domain.enums import MemberRole
from modules.members.dtos.member_dtos import MemberResponseDTO
from modules.projects.dtos.project_dtos import ProjectResponseDTO
from modules.tasks.domain.enums import TaskPriority, TaskStatus
from modules.tasks.dtos.task_dtos import (
    PopulatedTaskResponseDTO,
    TaskListResponseDTO,
    TaskResponseDTO,
)


class FakeAuditRepository(IMcpAuditRepository):
    def __init__(self) -> None:
        self.entries: list[McpAuditEntryEntity] = []

    async def create(
        self,
        user_id: str,
        token_id: str | None,
        tool_name: str,
        status: McpAuditStatus,
        workspace_id: str | None = None,
        project_id: str | None = None,
        task_id: str | None = None,
        error_code: str | None = None,
    ) -> McpAuditEntryEntity:
        entry = McpAuditEntryEntity(
            id=f"aud_{len(self.entries) + 1}",
            user_id=user_id,
            token_id=token_id,
            tool_name=tool_name,
            workspace_id=workspace_id,
            project_id=project_id,
            task_id=task_id,
            status=status,
            error_code=error_code,
            created_at=datetime.now(UTC),
        )
        self.entries.append(entry)
        return entry


class FakeGuardService:
    def __init__(self) -> None:
        self.cache: dict[str, dict] = {}

    async def check_rate_limit(self, token_id: str) -> bool:
        return True

    async def get_idempotent_result(self, user_id: str, idempotency_key: str):
        return self.cache.get(f"{user_id}:{idempotency_key}")

    async def store_idempotent_result(
        self, user_id: str, idempotency_key: str, payload: dict
    ):
        self.cache[f"{user_id}:{idempotency_key}"] = payload


@dataclass
class FakeMember:
    id: str
    workspace_id: str
    user_id: str
    role: MemberRole


@pytest.mark.asyncio
async def test_context_use_cases_workspace_project_members_and_isolation():
    ws_repo = AsyncMock()
    ws_repo.get_by_ids.return_value = [
        SimpleNamespace(id="ws_1", name="Engineering"),
    ]
    proj_repo = AsyncMock()
    proj_repo.list_by_workspace.return_value = [
        SimpleNamespace(id="proj_1", name="Meetly", workspace_id="ws_1"),
    ]
    member_repo = AsyncMock()
    member_repo.list_by_user.return_value = [
        FakeMember(
            id="mem_1", workspace_id="ws_1", user_id="u_1", role=MemberRole.ADMIN
        ),
    ]
    member_repo.get_member.side_effect = lambda ws_id, u_id: (
        FakeMember(
            id="mem_1", workspace_id="ws_1", user_id="u_1", role=MemberRole.ADMIN
        )
        if ws_id == "ws_1" and u_id == "u_1"
        else None
    )
    member_repo.list_by_workspace.return_value = [
        FakeMember(
            id="mem_1", workspace_id="ws_1", user_id="u_1", role=MemberRole.ADMIN
        ),
        FakeMember(
            id="mem_2", workspace_id="ws_1", user_id="u_2", role=MemberRole.MEMBER
        ),
    ]
    manage_client = AsyncMock()
    manage_client.list_users.return_value = [
        SimpleNamespace(id="u_1", name="Nguyen Huynh", email="huynh@dut.ai"),
        SimpleNamespace(id="u_2", name="Tran Minh", email="minh@dut.ai"),
    ]

    uc = McpContextUseCases(ws_repo, proj_repo, member_repo, manage_client)

    ws_res = await uc.list_workspaces(user_id="u_1")
    assert ws_res.total == 1
    assert ws_res.workspaces[0].id == "ws_1"

    proj_res = await uc.list_projects(
        user_id="u_1", payload=McpListProjectsInputDTO(workspace_id="ws_1")
    )
    assert proj_res.total == 1
    assert proj_res.projects[0].id == "proj_1"

    mem_res = await uc.list_workspace_members(
        user_id="u_1",
        payload=McpListMembersInputDTO(workspace_id="ws_1", search="minh"),
    )
    assert mem_res.total == 1
    assert mem_res.members[0].member_id == "mem_2"

    with pytest.raises(McpToolError) as exc_info:
        await uc.list_projects(
            user_id="u_1", payload=McpListProjectsInputDTO(workspace_id="ws_forbidden")
        )
    assert exc_info.value.error.code == McpErrorCode.FORBIDDEN_WORKSPACE


@pytest.mark.asyncio
async def test_create_task_defaults_idempotency_audit_and_validations():
    now = datetime.now(UTC)
    member_repo = AsyncMock()
    member_repo.get_member.side_effect = lambda ws_id, u_id: (
        FakeMember(
            id="mem_1", workspace_id="ws_1", user_id="u_1", role=MemberRole.ADMIN
        )
        if ws_id == "ws_1" and u_id == "u_1"
        else None
    )
    member_repo.get_by_id.side_effect = lambda m_id: (
        FakeMember(
            id="mem_2", workspace_id="ws_1", user_id="u_2", role=MemberRole.MEMBER
        )
        if m_id == "mem_2"
        else None
    )
    proj_repo = AsyncMock()
    proj_repo.get_by_id.side_effect = lambda p_id: (
        SimpleNamespace(id="proj_1", name="Meetly", workspace_id="ws_1")
        if p_id == "proj_1"
        else None
    )

    create_task_uc = AsyncMock()
    create_task_uc.execute.return_value = TaskResponseDTO(
        id="task_01",
        name="Setup MCP Server",
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM,
        labels=[],
        workspace_id="ws_1",
        project_id="proj_1",
        assignee_ids=["mem_2"],
        position=1000,
        due_date=None,
        description=None,
        created_at=now,
        updated_at=now,
    )

    audit_repo = FakeAuditRepository()
    guard = FakeGuardService()
    mcp_create_uc = McpCreateTaskUseCase(
        member_repo=member_repo,
        project_repo=proj_repo,
        create_task_uc=create_task_uc,
        audit_repo=audit_repo,
        guard_service=guard,  # type: ignore[arg-type]
    )

    payload = McpCreateTaskInputDTO(
        workspace_id="ws_1",
        project_id="proj_1",
        name="Setup MCP Server",
        assignee_ids=["mem_2"],
        idempotency_key="idem-1",
    )
    result = await mcp_create_uc.execute(
        user_id="u_1", token_id="tok_1", payload=payload
    )
    assert result.id == "task_01"
    assert result.status == TaskStatus.TODO
    assert result.priority == TaskPriority.MEDIUM
    assert "/workspaces/ws_1/tasks/task_01" in result.url
    assert len(audit_repo.entries) == 1
    assert audit_repo.entries[0].status == McpAuditStatus.SUCCESS

    # Idempotency replay returns cached result without calling create_task_uc again
    replay = await mcp_create_uc.execute(
        user_id="u_1", token_id="tok_1", payload=payload
    )
    assert replay.id == "task_01"
    assert create_task_uc.execute.await_count == 1

    # Invalid assignee raises INVALID_ASSIGNEE and logs FAILED audit
    with pytest.raises(McpToolError) as exc_info:
        await mcp_create_uc.execute(
            user_id="u_1",
            token_id="tok_1",
            payload=McpCreateTaskInputDTO(
                workspace_id="ws_1",
                project_id="proj_1",
                name="Bad Assignee",
                assignee_ids=["mem_outsider"],
            ),
        )
    assert exc_info.value.error.code == McpErrorCode.INVALID_ASSIGNEE
    assert audit_repo.entries[-1].status == McpAuditStatus.FAILED


@pytest.mark.asyncio
async def test_create_tasks_batch_partial_success_and_20_item_cap():
    now = datetime.now(UTC)
    member_repo = AsyncMock()
    member_repo.get_member.return_value = FakeMember(
        id="mem_1", workspace_id="ws_1", user_id="u_1", role=MemberRole.ADMIN
    )
    member_repo.get_by_id.return_value = FakeMember(
        id="mem_1", workspace_id="ws_1", user_id="u_1", role=MemberRole.ADMIN
    )
    proj_repo = AsyncMock()
    proj_repo.get_by_id.return_value = SimpleNamespace(
        id="proj_1", name="Meetly", workspace_id="ws_1"
    )

    seq = {"n": 0}

    async def fake_create(**kwargs):
        seq["n"] += 1
        return TaskResponseDTO(
            id=f"task_{seq['n']}",
            name=kwargs["name"],
            status=kwargs["status"],
            priority=kwargs["priority"],
            labels=kwargs.get("labels") or [],
            workspace_id=kwargs["workspace_id"],
            project_id=kwargs["project_id"],
            assignee_ids=kwargs.get("assignee_ids") or [],
            position=seq["n"] * 1000,
            due_date=kwargs.get("due_date"),
            description=kwargs.get("description"),
            created_at=now,
            updated_at=now,
        )

    create_task_uc = AsyncMock()
    create_task_uc.execute.side_effect = fake_create

    audit_repo = FakeAuditRepository()
    guard = FakeGuardService()
    single_uc = McpCreateTaskUseCase(
        member_repo=member_repo,
        project_repo=proj_repo,
        create_task_uc=create_task_uc,
        audit_repo=audit_repo,
        guard_service=guard,  # type: ignore[arg-type]
    )
    batch_uc = McpCreateTasksBatchUseCase(
        member_repo=member_repo,
        create_task_mcp_uc=single_uc,
        guard_service=guard,  # type: ignore[arg-type]
    )

    # Partial failure: 2 valid, 1 invalid due_date
    batch_res = await batch_uc.execute(
        user_id="u_1",
        token_id="tok_1",
        payload=McpCreateTasksBatchInputDTO(
            workspace_id="ws_1",
            project_id="proj_1",
            tasks=[
                McpBatchTaskItemDTO(name="Task 1"),
                McpBatchTaskItemDTO(name="Task Bad Date", due_date="not-a-date"),
                McpBatchTaskItemDTO(name="Task 3", priority=TaskPriority.HIGH),
            ],
        ),
    )
    assert batch_res.total_requested == 3
    assert batch_res.succeeded_count == 2
    assert batch_res.failed_count == 1
    assert batch_res.results[0].success is True
    assert batch_res.results[1].success is False
    assert batch_res.results[1].error is not None
    assert batch_res.results[1].error.code == McpErrorCode.INVALID_DUE_DATE
    assert batch_res.results[2].success is True
    assert create_task_uc.execute.await_count == 2

    # > 20 items rejected with BATCH_LIMIT_EXCEEDED
    with pytest.raises(McpToolError) as exc_info:
        await batch_uc.execute(
            user_id="u_1",
            token_id="tok_1",
            payload=McpCreateTasksBatchInputDTO(
                workspace_id="ws_1",
                project_id="proj_1",
                tasks=[McpBatchTaskItemDTO(name=f"Task {i}") for i in range(21)],
            ),
        )
    assert exc_info.value.error.code == McpErrorCode.BATCH_LIMIT_EXCEEDED


@pytest.mark.asyncio
async def test_search_tasks_filters_priority_and_limits():
    now = datetime.now(UTC)
    member_repo = AsyncMock()
    member_repo.get_member.return_value = FakeMember(
        id="mem_1", workspace_id="ws_1", user_id="u_1", role=MemberRole.ADMIN
    )
    proj_repo = AsyncMock()
    proj_repo.get_by_id.return_value = SimpleNamespace(
        id="proj_1", name="Meetly", workspace_id="ws_1"
    )
    proj_dto = ProjectResponseDTO(
        id="proj_1",
        name="Meetly",
        workspace_id="ws_1",
        image_url=None,
        created_at=now,
        updated_at=now,
    )
    member_dto = MemberResponseDTO(
        id="mem_1",
        workspace_id="ws_1",
        user_id="u_1",
        name="Nguyen Huynh",
        email="huynh@dut.ai",
        avatar_url=None,
        role=MemberRole.ADMIN,
        created_at=now,
        updated_at=now,
    )
    list_tasks_uc = AsyncMock()
    list_tasks_uc.execute.return_value = TaskListResponseDTO(
        documents=[
            PopulatedTaskResponseDTO(
                id="t_1",
                name="API MCP",
                status=TaskStatus.TODO,
                priority=TaskPriority.HIGH,
                labels=[],
                workspace_id="ws_1",
                project_id="proj_1",
                assignee_ids=["mem_1"],
                position=1000,
                due_date=None,
                description=None,
                created_at=now,
                updated_at=now,
                project=proj_dto,
                assignees=[member_dto],
            ),
            PopulatedTaskResponseDTO(
                id="t_2",
                name="API Docs",
                status=TaskStatus.TODO,
                priority=TaskPriority.LOW,
                labels=[],
                workspace_id="ws_1",
                project_id="proj_1",
                assignee_ids=[],
                position=2000,
                due_date=None,
                description=None,
                created_at=now,
                updated_at=now,
                project=proj_dto,
                assignees=[],
            ),
        ],
        total=2,
    )

    uc = McpSearchTasksUseCase(member_repo, proj_repo, list_tasks_uc)
    res = await uc.execute(
        user_id="u_1",
        payload=McpSearchTasksInputDTO(
            workspace_id="ws_1",
            project_id="proj_1",
            priority=TaskPriority.HIGH,
            limit=10,
        ),
    )
    assert res.total == 1
    assert res.tasks[0].id == "t_1"
    assert res.tasks[0].assignee_names == ["Nguyen Huynh"]
    assert "/workspaces/ws_1/tasks/t_1" in res.tasks[0].url
