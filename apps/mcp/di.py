from dishka import AsyncContainer, make_async_container

from core.database.session import DatabaseProvider
from core.storage.di import StorageProvider
from modules.identity.di import IdentityProvider
from modules.mcp.di import McpProvider
from modules.members.di import MemberProvider
from modules.notifications.di import NotificationProvider
from modules.projects.di import ProjectProvider
from modules.tasks.di import TaskProvider
from modules.workspaces.di import WorkspaceProvider


def create_mcp_container() -> AsyncContainer:
    """Instantiate Dishka DI container scoped to the standalone Meetly MCP service."""
    return make_async_container(
        DatabaseProvider(),
        StorageProvider(),
        IdentityProvider(),
        WorkspaceProvider(),
        MemberProvider(),
        ProjectProvider(),
        TaskProvider(),
        NotificationProvider(),
        McpProvider(),
    )
