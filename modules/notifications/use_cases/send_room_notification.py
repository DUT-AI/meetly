import asyncio
from datetime import UTC, datetime

from loguru import logger

from modules.notifications.domain.entities import RoomNotificationMessage
from modules.notifications.services.discord_service import DiscordService
from modules.notifications.services.zalo_bot_client import ZaloBotClient
from modules.notifications.services.zalo_sticker_service import (
    get_sticker_for_notification,
)


class SendRoomNotificationUseCase:
    """Delivers workspace room notifications to Discord and Zalo asynchronously."""

    def __init__(
        self,
        discord_service: DiscordService,
        zalo_client: ZaloBotClient,
    ) -> None:
        self.discord_service = discord_service
        self.zalo_client = zalo_client

    async def execute(self, message: RoomNotificationMessage) -> None:
        tasks = []
        if message.discord_room_id:
            tasks.append(self._send_discord(message))
        if message.zalo_room_id:
            tasks.append(self._send_zalo(message))
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _send_discord(self, message: RoomNotificationMessage) -> None:
        if not message.discord_room_id:
            return
        try:
            fields: list[dict[str, object]] = [
                {
                    "name": "🏢 Phòng ban",
                    "value": message.workspace_name,
                    "inline": True,
                },
            ]
            if message.project_name:
                fields.append(
                    {"name": "📁 Dự án", "value": message.project_name, "inline": True}
                )
            if message.assignee_name:
                fields.append(
                    {
                        "name": "👤 Người thực hiện",
                        "value": message.assignee_name,
                        "inline": True,
                    }
                )
            if message.actor_name:
                fields.append(
                    {
                        "name": "⚡ Người cập nhật",
                        "value": message.actor_name,
                        "inline": True,
                    }
                )

            description = message.content
            if message.old_status_label and message.new_status_label:
                description = (
                    f"Trạng thái công việc vừa đổi: **{message.old_status_label}** "
                    f"➔ **{message.new_status_label}**"
                )

            embed: dict[str, object] = {
                "title": f"📋 {message.title}",
                "description": description,
                "color": message.embed_color,
                "fields": fields,
                "footer": {"text": "Meetly Task Management"},
                "timestamp": datetime.now(UTC).isoformat(),
            }
            if message.action_url:
                embed["url"] = message.action_url

            header = (
                f"🔔 **[Meetly • {message.workspace_name}]** Công việc **{message.title}** "
                f"vừa đổi trạng thái sang **{message.new_status_label}**"
                if message.new_status_label
                else f"🔔 **[Meetly • {message.workspace_name}]** {message.title}"
            )
            await self.discord_service.send_message_to_channel(
                channel_id=message.discord_room_id,
                content=header,
                embed=embed,
            )
        except Exception as exc:
            logger.warning(f"[RoomNotification] Discord send failed: {exc}")

    async def _send_zalo(self, message: RoomNotificationMessage) -> None:
        if not message.zalo_room_id:
            return
        try:
            if message.old_status_label and message.new_status_label:
                lines = [
                    f"🔔 [Meetly • {message.workspace_name}]",
                    f"Công việc: {message.title}",
                    f"Trạng thái: {message.old_status_label} ➔ {message.new_status_label}",
                ]
                if message.project_name:
                    lines.append(f"Dự án: {message.project_name}")
                if message.assignee_name:
                    lines.append(f"Người thực hiện: {message.assignee_name}")
                if message.actor_name:
                    lines.append(f"Người cập nhật: {message.actor_name}")
                if message.action_url:
                    lines.append(f"👉 Chi tiết: {message.action_url}")
                text = "\n".join(lines)
            else:
                text = message.content

            await self.zalo_client.send_message(chat_id=message.zalo_room_id, text=text)

            if message.send_zalo_sticker:
                sticker_title = (
                    f"Trạng thái: {message.new_status_label}"
                    if message.new_status_label
                    else message.title
                )
                sticker_id = get_sticker_for_notification(
                    event_type=message.event_type,
                    title=sticker_title,
                    content=message.title,
                )
                if sticker_id:
                    await self.zalo_client.send_sticker(
                        chat_id=message.zalo_room_id, sticker=sticker_id
                    )
        except Exception as exc:
            logger.warning(f"[RoomNotification] Zalo send failed: {exc}")
