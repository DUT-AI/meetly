"""Public contract for the Workspaces module.

Other modules MUST import workspace read-only abstractions, entities, and DTOs
exclusively from here rather than from internal submodules (`domain`, `dtos`,
`models`, `repository`, `use_cases`).
"""

from collections.abc import Sequence
from typing import Protocol

from modules.workspaces.domain.entities import WorkspaceEntity
from modules.workspaces.dtos.workspace_dtos import (
    WorkspaceAnalyticsDTO,
    WorkspaceInfoResponseDTO,
    WorkspaceResponseDTO,
)


class IWorkspaceReader(Protocol):
    """Read-only gateway to look up workspaces by ID."""

    async def get_by_id(self, workspace_id: str) -> WorkspaceEntity | None: ...

    async def get_by_ids(
        self, workspace_ids: Sequence[str]
    ) -> list[WorkspaceEntity]: ...


__all__ = [
    "IWorkspaceReader",
    "WorkspaceAnalyticsDTO",
    "WorkspaceEntity",
    "WorkspaceInfoResponseDTO",
    "WorkspaceResponseDTO",
]
