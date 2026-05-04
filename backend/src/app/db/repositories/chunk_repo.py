from __future__ import annotations

from uuid import UUID

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunk import Chunk
from app.db.repositories.base import BaseRepository


class ChunkRepository(BaseRepository[Chunk]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Chunk, session)

    async def get_by_document(self, document_id: UUID) -> list[Chunk]:
        result = await self._session.execute(
            select(Chunk)
            .where(Chunk.document_id == document_id)
            .order_by(Chunk.chunk_index)
        )
        return list(result.scalars().all())

    async def delete_by_document(self, document_id: UUID) -> int:
        result = await self._session.execute(
            delete(Chunk).where(Chunk.document_id == document_id)
        )
        await self._session.flush()
        return result.rowcount  # type: ignore[return-value]

    async def similarity_search(
        self,
        embedding: list[float],
        top_k: int = 20,
        department: str | None = None,
    ) -> list[tuple[Chunk, float, str]]:
        """
        Dense vector cosine similarity search using pgvector.
        Returns (Chunk, cosine_similarity_score, document_title).
        Department filter targets documents.department (the actual DB column).
        """
        dept_filter = ""
        # Pass the embedding as a string so CAST works without SQLAlchemy
        # text() parameter name confusion from the ::type cast syntax.
        embedding_str = "[" + ",".join(str(float(x)) for x in embedding) + "]"
        params: dict = {"embedding": embedding_str, "top_k": top_k}
        if department:
            dept_filter = "AND (d.department = :department OR d.department IS NULL)"
            params["department"] = department

        query = text(f"""
            SELECT c.id,
                   1 - (c.embedding <=> CAST(:embedding AS vector)) AS score,
                   d.title AS doc_title
            FROM chunks c
            JOIN documents d ON c.document_id = d.id
            WHERE d.is_active = TRUE
              AND c.embedding IS NOT NULL
              {dept_filter}
            ORDER BY c.embedding <=> CAST(:embedding AS vector)
            LIMIT :top_k
        """)
        result = await self._session.execute(query, params)
        rows = result.fetchall()

        if not rows:
            return []

        chunk_ids = [row[0] for row in rows]
        score_map = {row[0]: float(row[1]) for row in rows}
        title_map = {row[0]: (row[2] or "") for row in rows}

        chunks_result = await self._session.execute(
            select(Chunk).where(Chunk.id.in_(chunk_ids))
        )
        chunks = {c.id: c for c in chunks_result.scalars().all()}
        return [
            (chunks[cid], score_map[cid], title_map[cid])
            for cid in chunk_ids
            if cid in chunks
        ]

    async def fulltext_search(
        self,
        query_text: str,
        top_k: int = 10,
        department: str | None = None,
    ) -> list[tuple[Chunk, float, str]]:
        """
        PostgreSQL full-text search fallback (tsquery-based).
        Returns (Chunk, ts_rank_score, document_title).
        """
        dept_filter = ""
        params: dict = {"query": query_text, "top_k": top_k}
        if department:
            dept_filter = "AND (d.department = :department OR d.department IS NULL)"
            params["department"] = department

        query = text(f"""
            SELECT c.id,
                   ts_rank(to_tsvector('english', c.content),
                           plainto_tsquery('english', :query)) AS score,
                   d.title AS doc_title
            FROM chunks c
            JOIN documents d ON c.document_id = d.id
            WHERE d.is_active = TRUE
              AND to_tsvector('english', c.content) @@ plainto_tsquery('english', :query)
              {dept_filter}
            ORDER BY score DESC
            LIMIT :top_k
        """)
        result = await self._session.execute(query, params)
        rows = result.fetchall()

        if not rows:
            return []

        chunk_ids = [row[0] for row in rows]
        score_map = {row[0]: float(row[1]) for row in rows}
        title_map = {row[0]: (row[2] or "") for row in rows}

        chunks_result = await self._session.execute(
            select(Chunk).where(Chunk.id.in_(chunk_ids))
        )
        chunks = {c.id: c for c in chunks_result.scalars().all()}
        return [
            (chunks[cid], score_map[cid], title_map[cid])
            for cid in chunk_ids
            if cid in chunks
        ]
