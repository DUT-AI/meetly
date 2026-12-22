"""Public contract for the Members module.

Other modules MUST import member abstractions, enums, entities, and DTOs
exclusively from here rather than from internal submodules (`domain`, `dtos`,
`models`, `repository`, `use_cases`).
"""

from typing import Protocol

from modules.members.domain.entities import MemberEntity
from modules.members.domain.enums import MemberRole
from modules.members.dtos.member_dtos import MemberResponseDTO


class IMemberGateway(Protocol):
    """Public gateway for workspace membership lookup and enrollment."""

    async def get_member(
        self, workspace_id: str, user_id: str
    ) -> MemberEntity | None: ...

    async def get_by_id(self, member_id: str) -> MemberEntity | None: ...

    async def list_by_workspace(self, workspace_id: str) -> list[MemberEntity]: ...

    async def list_by_user(self, user_id: str) -> list[MemberEntity]: ...

    async def add_member(
        self, workspace_id: str, user_id: str, role: MemberRole = MemberRole.MEMBER
    ) -> MemberEntity: ...


__all__ = [
    "IMemberGateway",
    "MemberEntity",
    "MemberResponseDTO",
    "MemberRole",
]
