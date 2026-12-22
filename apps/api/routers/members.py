from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Query
from pydantic import BaseModel

from apps.api.deps.auth import CurrentUser
from apps.api.schemas import DataResponse, DeletedEntityDTO
from modules.members.dtos.member_dtos import (
    AddMemberDTO,
    MemberResponseDTO,
    UpdateMemberRoleDTO,
)
from modules.members.use_cases import (
    AddMemberUseCase,
    ListMembersUseCase,
    RemoveMemberUseCase,
    UpdateMemberRoleUseCase,
)


class MemberListResponseDTO(BaseModel):
    documents: list[MemberResponseDTO]
    total: int


class MemberUpdatedDTO(BaseModel):
    id: str
    workspace_id: str


router = APIRouter(prefix="/api/v1/members", tags=["Members"])


@router.post(
    "",
    response_model=DataResponse[MemberResponseDTO],
    summary="Add a user as member to workspace",
)
@inject
async def add_member(
    payload: AddMemberDTO,
    current_user: CurrentUser,
    use_case: FromDishka[AddMemberUseCase],
) -> DataResponse[MemberResponseDTO]:
    new_member = await use_case.execute(
        workspace_id=payload.workspace_id,
        target_user_id=payload.user_id,
        role=payload.role,
        current_user_id=str(current_user.id),
    )
    return DataResponse(data=new_member)


@router.get(
    "",
    response_model=DataResponse[MemberListResponseDTO],
    summary="List members in a workspace",
)
@inject
async def list_members(
    current_user: CurrentUser,
    use_case: FromDishka[ListMembersUseCase],
    workspace_id: str | None = Query(
        None, alias="workspaceId", description="Workspace ID"
    ),
    workspace_id_snake: str | None = Query(
        None, alias="workspace_id", description="Workspace ID"
    ),
) -> DataResponse[MemberListResponseDTO]:
    target_id = workspace_id or workspace_id_snake
    if not target_id:
        return DataResponse(data=MemberListResponseDTO(documents=[], total=0))
    members = await use_case.execute(
        workspace_id=target_id,
        current_user_id=str(current_user.id),
    )
    return DataResponse(
        data=MemberListResponseDTO(
            documents=members,
            total=len(members),
        )
    )


@router.patch(
    "/{member_id}",
    response_model=DataResponse[MemberUpdatedDTO],
    summary="Update member role",
)
@inject
async def update_member_role(
    member_id: str,
    payload: UpdateMemberRoleDTO,
    current_user: CurrentUser,
    use_case: FromDishka[UpdateMemberRoleUseCase],
) -> DataResponse[MemberUpdatedDTO]:
    updated = await use_case.execute(
        member_id=member_id,
        new_role=payload.role,
        current_user_id=str(current_user.id),
    )
    return DataResponse(
        data=MemberUpdatedDTO(
            id=updated.id,
            workspace_id=updated.workspace_id,
        )
    )


@router.delete(
    "/{member_id}",
    response_model=DataResponse[DeletedEntityDTO],
    summary="Remove a member from workspace",
)
@inject
async def remove_member(
    member_id: str,
    current_user: CurrentUser,
    use_case: FromDishka[RemoveMemberUseCase],
) -> DataResponse[DeletedEntityDTO]:
    await use_case.execute(
        member_id=member_id,
        current_user_id=str(current_user.id),
    )
    return DataResponse(data=DeletedEntityDTO(id=member_id))
