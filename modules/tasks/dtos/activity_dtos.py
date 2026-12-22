from datetime import datetime

from pydantic import BaseModel, ConfigDict

from modules.tasks.dtos.comment_dtos import TaskCommentUserDTO


class TaskActivityResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    task_id: str
    workspace_id: str
    actor_id: str
    field: str
    old_value: str | None = None
    new_value: str | None = None
    created_at: datetime
    actor: TaskCommentUserDTO
