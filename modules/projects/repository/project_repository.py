import re
import unicodedata
from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from modules.projects.domain.entities import ProjectEntity
from modules.projects.domain.interfaces import IProjectRepository
from modules.projects.models.project import ProjectModel


def _strip_accents(value: str) -> str:
    replaced = value.replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", replaced)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def sanitize_project_identifier(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]", "", _strip_accents(raw)).upper()
    return cleaned[:10]


def derive_project_identifier(name: str) -> str:
    ascii_name = _strip_accents(name)
    words = [w for w in re.split(r"[^A-Za-z0-9]+", ascii_name) if w]
    if len(words) >= 2:
        candidate = "".join(w[0] for w in words[:4]).upper()
    elif len(words) == 1:
        candidate = words[0][:3].upper()
    else:
        candidate = "PRJ"
    if len(candidate) < 2:
        candidate = (candidate + "PRJ")[:3]
    return candidate[:10]


class SqlProjectRepository(IProjectRepository):
    """PostgreSQL implementation of IProjectRepository."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _resolve_unique_identifier(
        self,
        workspace_id: str,
        base: str,
        exclude_project_id: str | None = None,
    ) -> str:
        stmt = select(ProjectModel.id, ProjectModel.identifier).where(
            ProjectModel.workspace_id == workspace_id
        )
        result = await self.session.execute(stmt)
        existing = {
            row[1].upper()
            for row in result.all()
            if row[1] and row[0] != exclude_project_id
        }
        candidate = base[:10] or "PRJ"
        if candidate not in existing:
            return candidate
        for idx in range(2, 1000):
            suffix = str(idx)
            trimmed = f"{candidate[: 10 - len(suffix)]}{suffix}"
            if trimmed not in existing:
                return trimmed
        return candidate

    async def create(
        self,
        name: str,
        workspace_id: str,
        image_url: str | None = None,
        identifier: str | None = None,
    ) -> ProjectEntity:
        base_id = (
            sanitize_project_identifier(identifier)
            if identifier
            else derive_project_identifier(name)
        )
        resolved_identifier = await self._resolve_unique_identifier(
            workspace_id=workspace_id,
            base=base_id or "PRJ",
        )
        model = ProjectModel(
            name=name,
            identifier=resolved_identifier,
            workspace_id=workspace_id,
            image_url=image_url,
        )
        self.session.add(model)
        await self.session.flush()
        return model.to_entity()

    async def get_by_id(self, project_id: str) -> ProjectEntity | None:
        stmt = select(ProjectModel).where(ProjectModel.id == project_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        return model.to_entity() if model else None

    async def get_by_ids(self, project_ids: Sequence[str]) -> list[ProjectEntity]:
        if not project_ids:
            return []
        stmt = select(ProjectModel).where(ProjectModel.id.in_(project_ids))
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [m.to_entity() for m in models]

    async def list_by_workspace(self, workspace_id: str) -> list[ProjectEntity]:
        stmt = (
            select(ProjectModel)
            .where(ProjectModel.workspace_id == workspace_id)
            .order_by(ProjectModel.created_at.desc())
        )
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [m.to_entity() for m in models]

    async def update(
        self,
        project_id: str,
        name: str | None = None,
        image_url: str | None = None,
        clear_image: bool = False,
        identifier: str | None = None,
    ) -> ProjectEntity:
        stmt = select(ProjectModel).where(ProjectModel.id == project_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one()
        if name is not None:
            model.name = name
        if identifier is not None:
            sanitized = sanitize_project_identifier(identifier)
            if sanitized:
                model.identifier = await self._resolve_unique_identifier(
                    workspace_id=model.workspace_id,
                    base=sanitized,
                    exclude_project_id=project_id,
                )
        if clear_image:
            model.image_url = None
        elif image_url is not None:
            model.image_url = image_url
        await self.session.flush()
        return model.to_entity()

    async def delete(self, project_id: str) -> None:
        stmt = delete(ProjectModel).where(ProjectModel.id == project_id)
        await self.session.execute(stmt)
