from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class DataResponse(BaseModel, Generic[T]):
    """Standard `{ "data": ... }` envelope returned by Meetly REST endpoints."""

    data: T


class DeletedEntityDTO(BaseModel):
    """Standard payload returned after deleting an entity."""

    id: str
