from dataclasses import dataclass
from datetime import datetime


@dataclass
class NotificationEntity:
    id: str
    user_id: str
    actor_id: str | None
    actor_name: str | None
    actor_avatar_url: str | None
    workspace_id: str | None
    type: str
    title: str
    content: str
    entity_type: str
    entity_id: str
    action_url: str | None
    is_read: bool
    read_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass
class NotificationMessage:
    """Message object dispatched to multiple channels."""

    recipient_user_id: str
    event_type: str
    title: str
    content: str
    action_url: str | None = None
    actor_id: str | None = None
    actor_name: str | None = None
    actor_avatar_url: str | None = None
    workspace_id: str | None = None
    entity_type: str = "task"
    entity_id: str = ""
    channels: list[str] | None = None
    image_url: str | None = None
    sticker_id: str | None = None

    def to_dict(self) -> dict:
        return {
            "recipient_user_id": self.recipient_user_id,
            "event_type": self.event_type,
            "title": self.title,
            "content": self.content,
            "action_url": self.action_url,
            "actor_id": self.actor_id,
            "actor_name": self.actor_name,
            "actor_avatar_url": self.actor_avatar_url,
            "workspace_id": self.workspace_id,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "channels": self.channels,
            "image_url": self.image_url,
            "sticker_id": self.sticker_id,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "NotificationMessage":
        return cls(
            recipient_user_id=data.get("recipient_user_id", ""),
            event_type=data.get("event_type", ""),
            title=data.get("title", ""),
            content=data.get("content", ""),
            action_url=data.get("action_url"),
            actor_id=data.get("actor_id"),
            actor_name=data.get("actor_name"),
            actor_avatar_url=data.get("actor_avatar_url"),
            workspace_id=data.get("workspace_id"),
            entity_type=data.get("entity_type", "task"),
            entity_id=data.get("entity_id", ""),
            channels=data.get("channels"),
            image_url=data.get("image_url"),
            sticker_id=data.get("sticker_id"),
        )


@dataclass
class RoomNotificationMessage:
    """Workspace-level room notification dispatched asynchronously to Discord/Zalo groups."""

    event_type: str
    workspace_id: str
    workspace_name: str
    title: str
    content: str
    discord_room_id: str | None = None
    zalo_room_id: str | None = None
    action_url: str | None = None
    actor_name: str | None = None
    project_name: str | None = None
    assignee_name: str | None = None
    old_status_label: str | None = None
    new_status_label: str | None = None
    embed_color: int = 0x2563EB
    send_zalo_sticker: bool = False

    def to_dict(self) -> dict:
        return {
            "event_type": self.event_type,
            "workspace_id": self.workspace_id,
            "workspace_name": self.workspace_name,
            "title": self.title,
            "content": self.content,
            "discord_room_id": self.discord_room_id,
            "zalo_room_id": self.zalo_room_id,
            "action_url": self.action_url,
            "actor_name": self.actor_name,
            "project_name": self.project_name,
            "assignee_name": self.assignee_name,
            "old_status_label": self.old_status_label,
            "new_status_label": self.new_status_label,
            "embed_color": self.embed_color,
            "send_zalo_sticker": self.send_zalo_sticker,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RoomNotificationMessage":
        return cls(
            event_type=data.get("event_type", ""),
            workspace_id=data.get("workspace_id", ""),
            workspace_name=data.get("workspace_name", ""),
            title=data.get("title", ""),
            content=data.get("content", ""),
            discord_room_id=data.get("discord_room_id"),
            zalo_room_id=data.get("zalo_room_id"),
            action_url=data.get("action_url"),
            actor_name=data.get("actor_name"),
            project_name=data.get("project_name"),
            assignee_name=data.get("assignee_name"),
            old_status_label=data.get("old_status_label"),
            new_status_label=data.get("new_status_label"),
            embed_color=int(data.get("embed_color", 0x2563EB)),
            send_zalo_sticker=bool(data.get("send_zalo_sticker", False)),
        )
