from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, status

from apps.api.deps.auth import CurrentUser
from apps.api.schemas import DataResponse, DeletedEntityDTO
from modules.meetings.dtos.meeting_dtos import (
    CreateMeetingDTO,
    MeetingListResponseDTO,
    MeetingResponseDTO,
    UpdateMeetingDTO,
)
from modules.meetings.use_cases.meeting_use_cases import MeetingUseCases

router = APIRouter(
    prefix="/api/v1/workspaces/{workspace_id}/meetings", tags=["Meetings"]
)


@router.post(
    "",
    response_model=DataResponse[MeetingResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
@inject
async def create_meeting(
    workspace_id: str,
    payload: CreateMeetingDTO,
    current_user: CurrentUser,
    use_cases: FromDishka[MeetingUseCases],
) -> DataResponse[MeetingResponseDTO]:
    entity = await use_cases.create_meeting(
        workspace_id=workspace_id,
        title=payload.title,
        start_time=payload.start_time,
        end_time=payload.end_time,
        participants=payload.participants,
        report=payload.report,
        actor_id=str(current_user.id),
    )
    return DataResponse(data=MeetingResponseDTO.model_validate(entity))


@router.get("", response_model=DataResponse[MeetingListResponseDTO])
@inject
async def list_meetings(
    workspace_id: str,
    current_user: CurrentUser,
    use_cases: FromDishka[MeetingUseCases],
) -> DataResponse[MeetingListResponseDTO]:
    entities = await use_cases.list_meetings(
        workspace_id=workspace_id, actor_id=str(current_user.id)
    )
    docs = [MeetingResponseDTO.model_validate(e) for e in entities]
    return DataResponse(data=MeetingListResponseDTO(documents=docs, total=len(docs)))


@router.get("/{meeting_id}", response_model=DataResponse[MeetingResponseDTO])
@inject
async def get_meeting(
    workspace_id: str,
    meeting_id: str,
    current_user: CurrentUser,
    use_cases: FromDishka[MeetingUseCases],
) -> DataResponse[MeetingResponseDTO]:
    entity = await use_cases.get_meeting(
        meeting_id=meeting_id, actor_id=str(current_user.id)
    )
    return DataResponse(data=MeetingResponseDTO.model_validate(entity))


@router.patch("/{meeting_id}", response_model=DataResponse[MeetingResponseDTO])
@inject
async def update_meeting(
    workspace_id: str,
    meeting_id: str,
    payload: UpdateMeetingDTO,
    current_user: CurrentUser,
    use_cases: FromDishka[MeetingUseCases],
) -> DataResponse[MeetingResponseDTO]:
    entity = await use_cases.update_meeting(
        meeting_id=meeting_id,
        title=payload.title,
        start_time=payload.start_time,
        end_time=payload.end_time,
        participants=payload.participants,
        report=payload.report,
        actor_id=str(current_user.id),
    )
    return DataResponse(data=MeetingResponseDTO.model_validate(entity))


@router.delete("/{meeting_id}", response_model=DataResponse[DeletedEntityDTO])
@inject
async def delete_meeting(
    workspace_id: str,
    meeting_id: str,
    current_user: CurrentUser,
    use_cases: FromDishka[MeetingUseCases],
) -> DataResponse[DeletedEntityDTO]:
    await use_cases.delete_meeting(meeting_id=meeting_id, actor_id=str(current_user.id))
    return DataResponse(data=DeletedEntityDTO(id=meeting_id))
