"""Public contract for the Meetings module.

Other modules MUST import meeting abstractions and entities exclusively from
here rather than from internal submodules (`domain`, `dtos`, `models`,
`repository`, `use_cases`).
"""

from datetime import datetime
from typing import Any, Protocol

from modules.meetings.domain.entities import MeetingEntity


class IMeetingGateway(Protocol):
    """Public gateway to read and update meeting reports/metadata."""

    async def get_by_id(self, meeting_id: str) -> MeetingEntity | None: ...

    async def update(
        self,
        meeting_id: str,
        title: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        participants: list[str] | None = None,
        report: dict[str, Any] | None = None,
    ) -> MeetingEntity: ...


__all__ = [
    "IMeetingGateway",
    "MeetingEntity",
]
