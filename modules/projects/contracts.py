"""Public contract for the Projects module.

Other modules MUST import project abstractions, entities, and DTOs exclusively
from here rather than from internal submodules (`domain`, `dtos`, `models`,
`repository`, `use_cases`).
"""

from collections.abc import Sequence
from typing import Protocol

from modules.projects.domain.entities import ProjectEntity
from modules.projects.dtos.project_dtos import ProjectAnalyticsDTO, ProjectResponseDTO


class IProjectGateway(Protocol):
    """Public gateway for reading and provisioning workspace projects."""

    async def get_by_id(self, project_id: str) -> ProjectEntity | None: ...

    async def get_by_ids(self, project_ids: Sequence[str]) -> list[ProjectEntity]: ...

    async def list_by_workspace(self, workspace_id: str) -> list[ProjectEntity]: ...

    async def create(
        self,
        name: str,
        workspace_id: str,
        image_url: str | None = None,
    ) -> ProjectEntity: ...


__all__ = [
    "IProjectGateway",
    "ProjectAnalyticsDTO",
    "ProjectEntity",
    "ProjectResponseDTO",
]
