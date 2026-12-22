"""Public contract for the Identity module.

Other modules MUST import identity abstractions and DTOs exclusively from here
rather than from internal submodules (`client`, `dtos`, `domain`, `repository`).
"""

from typing import Protocol

from modules.identity.dtos.user_dtos import UserOptionDTO, UserProfileDetailDTO


class IIdentityGateway(Protocol):
    """Read-only gateway to look up user profiles and options."""

    async def list_users(
        self,
        search: str | None = None,
    ) -> list[UserOptionDTO]: ...

    async def get_user(self, user_id: str | int) -> UserProfileDetailDTO | None: ...

    async def invalidate_user_cache(self, user_id: str | int) -> None: ...


__all__ = [
    "IIdentityGateway",
    "UserOptionDTO",
    "UserProfileDetailDTO",
]
