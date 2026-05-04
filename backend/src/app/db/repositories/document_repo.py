from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunk import Chunk
from app.db.models.document import Document
from app.db.repositories.base import BaseRepository


class DocumentRepository(BaseRepository[Document]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Document, session)

    async def get_by_hash(self, file_hash: str) -> Document | None:
        result = await self._session.execute(
            select(Document).where(
                Document.file_hash == file_hash, Document.is_active.is_(True)
            )
        )
        return result.scalar_one_or_none()

    async def get_by_path(self, source_path: str) -> Document | None:
        result = await self._session.execute(
            select(Document).where(
                Document.source_path == source_path, Document.is_active.is_(True)
            )
        )
        return result.scalar_one_or_none()

    async def list_active(
        self,
        department: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> list[tuple[Document, int]]:
        chunk_count_subq = (
            select(func.count(Chunk.id))
            .where(Chunk.document_id == Document.id)
            .correlate(Document)
            .scalar_subquery()
        )
        q = select(Document, chunk_count_subq.label("chunk_count")).where(
            Document.is_active.is_(True)
        )
        if department:
            q = q.where(Document.department == department)
        q = q.offset(offset).limit(limit).order_by(Document.created_at.desc())
        result = await self._session.execute(q)
        return [(row.Document, row.chunk_count) for row in result]

    async def soft_delete(self, document_id: UUID) -> None:
        await self._session.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(is_active=False)
        )
        await self._session.flush()
