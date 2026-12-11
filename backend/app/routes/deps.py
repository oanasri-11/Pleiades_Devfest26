"""Shared FastAPI route dependencies and pagination helpers."""

from typing import Annotated, Any, TypeVar

from fastapi import Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import get_db
from app.schemas.common import Page

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class PageParams:
    """Standard keyset pagination query parameters."""

    def __init__(
        self,
        cursor: str | None = Query(default=None),
        limit: int = Query(
            default=settings.DEFAULT_PAGE_SIZE,
            ge=1,
            le=settings.MAX_PAGE_SIZE,
        ),
    ) -> None:
        self.cursor = cursor
        self.limit = limit


DBSession = Annotated[Session, Depends(get_db)]
Pagination = Annotated[PageParams, Depends()]


def build_page(
    items: list[Any],
    next_cursor: str | None,
    schema_cls: type[SchemaT],
) -> Page[SchemaT]:
    """Validate ORM items into a typed Page response."""
    return Page(
        items=[schema_cls.model_validate(item) for item in items],
        next_cursor=next_cursor,
    )
