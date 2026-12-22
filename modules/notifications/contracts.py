"""Public contract for the Notifications module.

Other modules MUST import notification abstractions, message payloads, and
helpers exclusively from here rather than from internal submodules (`dispatcher`,
`domain`, `services`, `channels`, `repository`).
"""

from typing import Protocol

from modules.notifications.domain.entities import (
    NotificationMessage,
    RoomNotificationMessage,
)
from modules.notifications.services.zalo_sticker_service import (
    get_random_angry_sticker,
)


class INotificationGateway(Protocol):
    """Public gateway to dispatch user and workspace-room notifications."""

    async def dispatch(self, message: NotificationMessage) -> None: ...

    async def dispatch_room(self, message: RoomNotificationMessage) -> None: ...

    async def process_directly(self, message: NotificationMessage) -> None: ...


__all__ = [
    "INotificationGateway",
    "NotificationMessage",
    "RoomNotificationMessage",
    "get_random_angry_sticker",
]
