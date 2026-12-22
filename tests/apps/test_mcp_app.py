from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from mcp.server.auth.provider import AccessToken, TokenVerifier

from apps.mcp.main import build_mcp_app
from modules.mcp.services.oauth_service import McpOAuthService

EXPECTED_TOOLS = {
    "list_workspaces",
    "list_projects",
    "list_workspace_members",
    "search_tasks",
    "get_task",
    "create_task",
    "create_tasks_batch",
    "update_task",
    "add_comment",
}


class _StaticTokenVerifier(TokenVerifier):
    async def verify_token(self, token: str) -> AccessToken | None:
        if token != "mtly_mcp_test_valid":
            return None
        return AccessToken(
            token=token,
            client_id="tok_test_1",
            scopes=["mcp:tools"],
            subject="user_1",
            claims={"user_id": "user_1", "token_id": "tok_test_1"},
        )


class _DummyRequestContainer:
    def __init__(self, oauth_service: McpOAuthService) -> None:
        self._oauth = oauth_service

    async def get(self, dep_type: Any) -> Any:
        if dep_type is McpOAuthService:
            return self._oauth
        raise LookupError(f"Unexpected dependency: {dep_type}")


class _DummyContainer:
    def __init__(self) -> None:
        self._oauth = McpOAuthService(redis_client=None)

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[_DummyRequestContainer]:
        yield _DummyRequestContainer(self._oauth)

    async def close(self) -> None:
        return None


@pytest.mark.asyncio
async def test_standalone_mcp_app_oauth_metadata_and_tools_list() -> None:
    app = build_mcp_app(
        container=_DummyContainer(),  # type: ignore[arg-type]
        token_verifier=_StaticTokenVerifier(),
        public_base_url="https://meetly.dutai.io.vn",
    )

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://meetly.dutai.io.vn"
        ) as client:
            health = await client.get("/health")
            assert health.status_code == 200
            assert health.json()["service"] == "meetly-mcp"

            pr_root = await client.get(
                "/.well-known/oauth-protected-resource",
                headers={
                    "Host": "meetly.dutai.io.vn",
                    "X-Forwarded-Proto": "http",
                    "CF-Visitor": '{"scheme":"https"}',
                },
            )
            assert pr_root.status_code == 200
            assert pr_root.json()["resource"] == "https://meetly.dutai.io.vn/mcp"

            pr_suffixed = await client.get("/.well-known/oauth-protected-resource/mcp")
            assert pr_suffixed.status_code == 200

            auth_meta = await client.get(
                "/.well-known/oauth-authorization-server",
                headers={
                    "Host": "meetly.dutai.io.vn",
                    "X-Forwarded-Proto": "http",
                    "CF-Visitor": '{"scheme":"https"}',
                },
            )
            assert auth_meta.status_code == 200
            meta_json = auth_meta.json()
            assert meta_json["issuer"] == "https://meetly.dutai.io.vn"
            assert (
                meta_json["authorization_endpoint"]
                == "https://meetly.dutai.io.vn/oauth/authorize"
            )
            assert (
                meta_json["token_endpoint"] == "https://meetly.dutai.io.vn/oauth/token"
            )
            assert (
                meta_json["registration_endpoint"]
                == "https://meetly.dutai.io.vn/oauth/register"
            )

            unauth = await client.post(
                "/mcp",
                headers={"Accept": "application/json, text/event-stream"},
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "pytest", "version": "1.0"},
                    },
                },
            )
            assert unauth.status_code == 401
            assert "resource_metadata=" in unauth.headers.get("www-authenticate", "")

            init_res = await client.post(
                "/mcp",
                headers={
                    "Authorization": "Bearer mtly_mcp_test_valid",
                    "Accept": "application/json, text/event-stream",
                },
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "pytest", "version": "1.0"},
                    },
                },
            )
            assert init_res.status_code == 200
            assert init_res.json()["result"]["serverInfo"]["name"] == "meetly-mcp-server"

            tools_res = await client.post(
                "/mcp",
                headers={
                    "Authorization": "Bearer mtly_mcp_test_valid",
                    "Accept": "application/json, text/event-stream",
                },
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            )
            assert tools_res.status_code == 200
            tools_payload = tools_res.json()["result"]["tools"]
            tools_by_name = {t["name"]: t for t in tools_payload}
            assert set(tools_by_name.keys()) == EXPECTED_TOOLS
            assert tools_by_name["list_workspaces"]["annotations"]["readOnlyHint"] is True
            assert tools_by_name["create_task"]["annotations"]["readOnlyHint"] is False
            assert (
                "member_id"
                in tools_by_name["create_task"]["inputSchema"]["properties"][
                    "assignee_ids"
                ]["description"]
            )

            prompts_res = await client.post(
                "/mcp",
                headers={
                    "Authorization": "Bearer mtly_mcp_test_valid",
                    "Accept": "application/json, text/event-stream",
                },
                json={"jsonrpc": "2.0", "id": 3, "method": "prompts/list", "params": {}},
            )
            assert prompts_res.status_code == 200
            prompt_names = {p["name"] for p in prompts_res.json()["result"]["prompts"]}
            assert prompt_names == {
                "create_tasks_from_meeting",
                "project_status_report",
            }
