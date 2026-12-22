from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from modules.mcp.domain.entities import McpAccessTokenEntity
from modules.mcp.domain.enums import McpErrorCode
from modules.mcp.dtos.tool_dtos import (
    McpListWorkspacesOutputDTO,
    McpTaskResultDTO,
    McpWorkspaceItemDTO,
)
from modules.mcp.protocol.mcp_server import (
    MCP_PROTOCOL_VERSION,
    V1_TOOL_DEFINITIONS,
    McpAuthError,
    McpServerHandler,
)
from modules.mcp.services.token_crypto import generate_mcp_token
from modules.members.domain.enums import MemberRole
from modules.tasks.domain.enums import TaskPriority, TaskStatus


def _build_handler(token_repo=None, guard=None, context_uc=None, create_task_uc=None):
    token_repo = token_repo or AsyncMock()
    guard = guard or AsyncMock()
    guard.check_rate_limit.return_value = True
    context_uc = context_uc or AsyncMock()
    search_uc = AsyncMock()
    create_task_uc = create_task_uc or AsyncMock()
    batch_uc = AsyncMock()
    return McpServerHandler(
        token_repo=token_repo,
        guard_service=guard,
        context_uc=context_uc,
        search_tasks_uc=search_uc,
        create_task_uc=create_task_uc,
        create_tasks_batch_uc=batch_uc,
    )


@pytest.mark.asyncio
async def test_authenticate_bearer_valid_revoked_expired_and_missing():
    raw_token, prefix, token_hash = generate_mcp_token()
    now = datetime.now(UTC)

    active_entity = McpAccessTokenEntity(
        id="tok_1",
        user_id="u_1",
        name="Agent",
        token_prefix=prefix,
        token_hash=token_hash,
        expires_at=now + timedelta(days=30),
        last_used_at=None,
        revoked_at=None,
        created_at=now,
        updated_at=now,
    )
    token_repo = AsyncMock()
    token_repo.get_by_hash.return_value = active_entity
    handler = _build_handler(token_repo=token_repo)

    user_id, token_id = await handler.authenticate_bearer(f"Bearer {raw_token}")
    assert user_id == "u_1"
    assert token_id == "tok_1"
    token_repo.touch_last_used_at.assert_awaited_once()

    # Missing header -> 401 UNAUTHORIZED
    with pytest.raises(McpAuthError) as exc_missing:
        await handler.authenticate_bearer(None)
    assert exc_missing.value.status_code == 401
    assert exc_missing.value.error.code == McpErrorCode.UNAUTHORIZED

    # Revoked token -> 401 TOKEN_REVOKED immediately
    active_entity.revoked_at = now
    with pytest.raises(McpAuthError) as exc_revoked:
        await handler.authenticate_bearer(f"Bearer {raw_token}")
    assert exc_revoked.value.status_code == 401
    assert exc_revoked.value.error.code == McpErrorCode.TOKEN_REVOKED

    # Expired token -> 401 TOKEN_EXPIRED
    active_entity.revoked_at = None
    active_entity.expires_at = now - timedelta(seconds=1)
    with pytest.raises(McpAuthError) as exc_expired:
        await handler.authenticate_bearer(f"Bearer {raw_token}")
    assert exc_expired.value.status_code == 401
    assert exc_expired.value.error.code == McpErrorCode.TOKEN_EXPIRED


@pytest.mark.asyncio
async def test_tools_list_exposes_strictly_six_v1_read_and_create_tools():
    handler = _build_handler()

    init_res = await handler.handle_jsonrpc(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        user_id="u_1",
        token_id="tok_1",
    )
    assert init_res is not None
    assert init_res["result"]["protocolVersion"] == MCP_PROTOCOL_VERSION

    list_res = await handler.handle_jsonrpc(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        user_id="u_1",
        token_id="tok_1",
    )
    assert list_res is not None
    tool_names = [t["name"] for t in list_res["result"]["tools"]]
    assert tool_names == [
        "list_workspaces",
        "list_projects",
        "list_workspace_members",
        "search_tasks",
        "create_task",
        "create_tasks_batch",
    ]
    assert len(V1_TOOL_DEFINITIONS) == 6
    assert all("update" not in name and "delete" not in name for name in tool_names)

    # Calling an unsupported update/delete tool returns isError=True
    call_res = await handler.handle_jsonrpc(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "delete_task", "arguments": {"task_id": "t_1"}},
        },
        user_id="u_1",
        token_id="tok_1",
    )
    assert call_res is not None
    assert call_res["result"]["isError"] is True
    assert (
        call_res["result"]["structuredContent"]["code"] == McpErrorCode.VALIDATION_ERROR
    )


@pytest.mark.asyncio
async def test_tools_call_list_workspaces_and_create_task_roundtrip():
    now = datetime.now(UTC)
    context_uc = AsyncMock()
    context_uc.list_workspaces.return_value = McpListWorkspacesOutputDTO(
        workspaces=[
            McpWorkspaceItemDTO(id="ws_1", name="Engineering", role=MemberRole.ADMIN)
        ],
        total=1,
    )
    create_task_uc = AsyncMock()
    create_task_uc.execute.return_value = McpTaskResultDTO(
        id="task_99",
        name="Auto task from chat",
        status=TaskStatus.TODO,
        priority=TaskPriority.HIGH,
        labels=["mcp"],
        workspace_id="ws_1",
        project_id="proj_1",
        assignee_ids=[],
        due_date=None,
        url="http://localhost:3000/workspaces/ws_1/tasks/task_99",
        created_at=now,
    )
    handler = _build_handler(context_uc=context_uc, create_task_uc=create_task_uc)

    ws_rpc = await handler.handle_jsonrpc(
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {"name": "list_workspaces", "arguments": {}},
        },
        user_id="u_1",
        token_id="tok_1",
    )
    assert ws_rpc is not None
    assert ws_rpc["result"]["isError"] is False
    assert ws_rpc["result"]["structuredContent"]["total"] == 1

    create_rpc = await handler.handle_jsonrpc(
        {
            "jsonrpc": "2.0",
            "id": 11,
            "method": "tools/call",
            "params": {
                "name": "create_task",
                "arguments": {
                    "workspace_id": "ws_1",
                    "project_id": "proj_1",
                    "name": "Auto task from chat",
                    "priority": "HIGH",
                    "labels": ["mcp"],
                },
            },
        },
        user_id="u_1",
        token_id="tok_1",
    )
    assert create_rpc is not None
    assert create_rpc["result"]["isError"] is False
    assert create_rpc["result"]["structuredContent"]["id"] == "task_99"
    assert (
        "/workspaces/ws_1/tasks/task_99"
        in create_rpc["result"]["structuredContent"]["url"]
    )
