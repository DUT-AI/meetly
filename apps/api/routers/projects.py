from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, File, Form, Query, UploadFile, status

from apps.api.deps.auth import CurrentUser
from apps.api.schemas import DataResponse, DeletedEntityDTO
from modules.projects.dtos.project_dtos import (
    ProjectAnalyticsDTO,
    ProjectListResponseDTO,
    ProjectResponseDTO,
)
from modules.projects.use_cases import (
    CreateProjectUseCase,
    DeleteProjectUseCase,
    GetProjectUseCase,
    ListProjectsUseCase,
    UpdateProjectUseCase,
)
from modules.tasks.use_cases import GetProjectAnalyticsUseCase

router = APIRouter(prefix="/api/v1/projects", tags=["Projects"])


@router.post(
    "",
    response_model=DataResponse[ProjectResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create a new project",
)
@inject
async def create_project(
    current_user: CurrentUser,
    use_case: FromDishka[CreateProjectUseCase],
    name: str = Form(...),
    workspace_id: str = Form(..., alias="workspaceId"),
    identifier: str | None = Form(None),
    image: UploadFile | None = File(None),
) -> DataResponse[ProjectResponseDTO]:
    image_data = image.file if image else None
    image_filename = image.filename if image else None
    content_type = image.content_type if image else None

    result = await use_case.execute(
        name=name,
        workspace_id=workspace_id,
        user_id=str(current_user.id),
        image_data=image_data,
        image_filename=image_filename,
        content_type=content_type,
        identifier=identifier,
    )
    return DataResponse(data=result)


@router.get(
    "",
    response_model=DataResponse[ProjectListResponseDTO],
    summary="List projects in a workspace",
)
@inject
async def list_projects(
    current_user: CurrentUser,
    use_case: FromDishka[ListProjectsUseCase],
    workspace_id: str = Query(..., alias="workspaceId"),
) -> DataResponse[ProjectListResponseDTO]:
    result = await use_case.execute(
        workspace_id=workspace_id,
        user_id=str(current_user.id),
    )
    return DataResponse(data=result)


@router.get(
    "/{project_id}",
    response_model=DataResponse[ProjectResponseDTO],
    summary="Get project details",
)
@inject
async def get_project(
    project_id: str,
    current_user: CurrentUser,
    use_case: FromDishka[GetProjectUseCase],
) -> DataResponse[ProjectResponseDTO]:
    result = await use_case.execute(
        project_id=project_id,
        user_id=str(current_user.id),
    )
    return DataResponse(data=result)


@router.patch(
    "/{project_id}",
    response_model=DataResponse[ProjectResponseDTO],
    summary="Update project",
)
@inject
async def update_project(
    project_id: str,
    current_user: CurrentUser,
    use_case: FromDishka[UpdateProjectUseCase],
    name: str | None = Form(None),
    identifier: str | None = Form(None),
    image: UploadFile | None = File(None),
    remove_image: bool = Form(False),
) -> DataResponse[ProjectResponseDTO]:
    image_data = image.file if image else None
    image_filename = image.filename if image else None
    content_type = image.content_type if image else None

    result = await use_case.execute(
        project_id=project_id,
        user_id=str(current_user.id),
        name=name,
        image_data=image_data,
        image_filename=image_filename,
        content_type=content_type,
        remove_image=remove_image,
        identifier=identifier,
    )
    return DataResponse(data=result)


@router.delete(
    "/{project_id}",
    response_model=DataResponse[DeletedEntityDTO],
    summary="Delete project",
)
@inject
async def delete_project(
    project_id: str,
    current_user: CurrentUser,
    use_case: FromDishka[DeleteProjectUseCase],
) -> DataResponse[DeletedEntityDTO]:
    await use_case.execute(
        project_id=project_id,
        user_id=str(current_user.id),
    )
    return DataResponse(data=DeletedEntityDTO(id=project_id))


@router.get(
    "/{project_id}/analytics",
    response_model=DataResponse[ProjectAnalyticsDTO],
    summary="Get project analytics",
)
@inject
async def get_project_analytics(
    project_id: str,
    current_user: CurrentUser,
    use_case: FromDishka[GetProjectAnalyticsUseCase],
) -> DataResponse[ProjectAnalyticsDTO]:
    result = await use_case.execute(
        project_id=project_id,
        user_id=str(current_user.id),
    )
    return DataResponse(data=result)
