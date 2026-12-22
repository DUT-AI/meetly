from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from modules.meetings.contracts import IMeetingGateway
from modules.meetings.domain.interfaces import IMeetingRepository
from modules.meetings.repository.meeting_repository import SqlMeetingRepository
from modules.meetings.use_cases.meeting_reminder_use_cases import (
    CheckUpcomingMeetingsUseCase,
)
from modules.meetings.use_cases.meeting_use_cases import MeetingUseCases


class MeetingProvider(Provider):
    """Dependency injection provider for meetings module."""

    scope = Scope.REQUEST

    @provide
    def provide_meeting_repo(self, session: AsyncSession) -> IMeetingRepository:
        return SqlMeetingRepository(session)

    @provide
    def provide_meeting_gateway(self, repo: IMeetingRepository) -> IMeetingGateway:
        return repo

    meeting_use_cases = provide(MeetingUseCases)
    meeting_reminder_use_cases = provide(CheckUpcomingMeetingsUseCase)
