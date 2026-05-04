"""
Celery tasks for document ingestion and deletion.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import uuid
from datetime import datetime, timezone

from celery import Celery

from app.config.settings import settings

logger = logging.getLogger(__name__)

celery_app = Celery(
    "rag_ingestion",
    broker=settings.celery.broker_url,
    backend=settings.celery.result_backend,
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    task_routes={"app.ingestion.tasks.*": {"queue": "ingestion"}},
)


@celery_app.task(bind=True, name="app.ingestion.tasks.ingest_document_task", max_retries=3)
def ingest_document_task(
    self,
    file_path: str,
    file_hash: str,
    title: str,
    department: str | None,
    uploaded_by: str | None,
) -> dict:
    """Synchronous Celery task wrapper — runs async pipeline in a new event loop."""
    try:
        return asyncio.run(
            _ingest_pipeline(
                file_path=file_path,
                file_hash=file_hash,
                title=title,
                department=department,
                uploaded_by=uploaded_by,
                job_id=self.request.id or str(uuid.uuid4()),
            )
        )
    except Exception as exc:
        logger.exception("Ingestion task failed for %s", file_path)
        raise self.retry(exc=exc, countdown=60) from exc


async def _ingest_pipeline(
    file_path: str,
    file_hash: str,
    title: str,
    department: str | None,
    uploaded_by: str | None,
    job_id: str,
) -> dict:
    import os

    from app.db.session import AsyncSessionLocal
    from app.embeddings import get_embedder
    from app.ingestion.chunkers.recursive_splitter import split_text
    from app.ingestion.enricher import enrich_chunks_batch
    from app.ingestion.loaders import get_loader
    from app.search.indexer import bulk_index_chunks

    loader = get_loader(file_path)
    text = loader.load(file_path)
    file_ext = os.path.splitext(file_path)[1].lower().lstrip(".")
    file_size = os.path.getsize(file_path)

    # Chunk the document
    chunks = split_text(text, department=department)
    total = len(chunks)
    logger.info("Ingesting %s: %d chunks", title, total)

    # Enrich chunks in parallel batches
    contents = [c["content"] for c in chunks]
    enrichments = await enrich_chunks_batch(contents)

    # Embed all chunks
    embedder = get_embedder()
    embeddings = await embedder.embed_documents(contents)

    # Persist to PostgreSQL + Elasticsearch
    async with AsyncSessionLocal() as session:
        doc_id = uuid.uuid4()
        # Insert document record
        from app.db.models.document import Document
        from app.db.models.chunk import Chunk

        doc = Document(
            id=doc_id,
            title=title,
            source_path=file_path,
            file_type=file_ext,
            department=department,
            file_hash=file_hash,
            file_size_bytes=file_size,
            uploaded_by=uuid.UUID(uploaded_by) if uploaded_by else None,
        )
        session.add(doc)
        await session.flush()

        # Build chunk ORM objects
        chunk_objects = []
        es_docs = []
        now_iso = datetime.now(tz=timezone.utc).isoformat()

        for idx, (chunk_data, enrichment, embedding) in enumerate(
            zip(chunks, enrichments, embeddings)
        ):
            cid = uuid.uuid4()
            c = Chunk(
                id=cid,
                document_id=doc_id,
                chunk_index=idx,
                content=chunk_data["content"],
                token_count=chunk_data["token_count"],
                char_count=chunk_data["char_count"],
                title=enrichment["title"] or None,
                summary=enrichment["summary"] or None,
                keyword_tags=enrichment["keywords"],
                embedding=embedding,
                es_doc_id=str(cid),
            )
            chunk_objects.append(c)
            es_docs.append({
                "chunk_id": str(cid),
                "document_id": str(doc_id),
                "content": chunk_data["content"],
                "title": enrichment["title"] or "",
                "summary": enrichment["summary"] or "",
                "keyword_tags": enrichment["keywords"],
                "department": department or "global",
                "file_type": file_ext,
                "chunk_index": idx,
                "token_count": chunk_data["token_count"],
                "language": "en",
                "created_at": now_iso,
            })

        session.add_all(chunk_objects)

        # Bulk index to Elasticsearch before committing PostgreSQL
        try:
            indexed = await bulk_index_chunks(es_docs)
            logger.info("ES indexed %d/%d chunks", indexed, total)
        except Exception as es_exc:
            logger.error("ES bulk index failed — rolling back PostgreSQL: %s", es_exc)
            await session.rollback()
            raise

        await session.commit()

    logger.info("Ingestion complete: doc_id=%s, chunks=%d", doc_id, total)
    return {"document_id": str(doc_id), "chunks": total, "status": "completed"}


@celery_app.task(bind=True, name="app.ingestion.tasks.delete_document_by_path_task")
def delete_document_by_path_task(self, file_path: str) -> dict:
    """Delete all chunks for the document at the given file path."""
    return asyncio.run(_delete_by_path(file_path))


async def _delete_by_path(file_path: str) -> dict:
    from app.db.session import AsyncSessionLocal
    from app.db.repositories.document_repo import DocumentRepository
    from app.search.indexer import delete_document_chunks as es_delete

    async with AsyncSessionLocal() as session:
        repo = DocumentRepository(session)
        doc = await repo.get_by_path(file_path)
        if not doc:
            logger.warning("delete_by_path: no document found for path=%s", file_path)
            return {"status": "not_found", "file_path": file_path}

        doc_id = str(doc.id)
        await es_delete(doc_id)
        await repo.soft_delete(doc.id)
        await session.commit()

    logger.info("Deleted document at path=%s (id=%s)", file_path, doc_id)
    return {"status": "deleted", "document_id": doc_id}
