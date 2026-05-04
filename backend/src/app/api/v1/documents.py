from __future__ import annotations

import hashlib
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_role
from app.db.session import get_session
from app.db.repositories.document_repo import DocumentRepository
from app.models.document import DocumentResponse, IngestionJobResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/kb", tags=["knowledge-base"])

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "/data/uploads")
ALLOWED_TYPES = {".pdf", ".docx", ".txt"}


@router.post("/ingest", status_code=status.HTTP_202_ACCEPTED)
async def ingest_document(
    file: Annotated[UploadFile, File()],
    department: Annotated[str | None, Form()] = None,
    title: Annotated[str | None, Form()] = None,
    session: AsyncSession = Depends(get_session),
    current_user=Depends(require_role("moderator")),
) -> dict:
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported file type: {ext}. Allowed: {ALLOWED_TYPES}",
        )

    content = await file.read()
    file_hash = hashlib.sha256(content).hexdigest()

    # Check for duplicate
    repo = DocumentRepository(session)
    existing = await repo.get_by_hash(file_hash)
    if existing:
        return {"job_id": None, "status": "skipped", "reason": "File already ingested (hash match)"}

    # Save to upload dir
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    save_path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4()}{ext}")
    with open(save_path, "wb") as f:
        f.write(content)

    # Enqueue Celery ingestion task
    from app.ingestion.tasks import ingest_document_task
    result = ingest_document_task.delay(
        file_path=save_path,
        file_hash=file_hash,
        title=title or file.filename,
        department=department,
        uploaded_by=current_user.user_id,
    )

    return {"job_id": result.id, "status": "queued"}


@router.get("/status/{job_id}", response_model=IngestionJobResponse)
async def get_ingestion_status(
    job_id: str,
    current_user=Depends(require_role("moderator")),
) -> IngestionJobResponse:
    from celery.result import AsyncResult
    from app.ingestion.worker import celery_app

    result = AsyncResult(job_id, app=celery_app)
    state = result.state  # PENDING / STARTED / SUCCESS / FAILURE / RETRY

    status_map = {
        "PENDING": "queued",
        "STARTED": "processing",
        "RETRY": "retrying",
        "SUCCESS": "completed",
        "FAILURE": "failed",
    }

    info = result.info or {}
    error_msg: str | None = None

    if state == "FAILURE":
        error_msg = str(result.result) if result.result else "Unknown error"
        info = {}
    elif state == "SUCCESS" and isinstance(result.result, dict):
        info = result.result

    return IngestionJobResponse(
        job_id=job_id,
        document_id=info.get("document_id") if isinstance(info, dict) else None,
        status=status_map.get(state, state.lower()),
        stage=info.get("stage") if isinstance(info, dict) else None,
        total_chunks=info.get("total_chunks") if isinstance(info, dict) else None,
        processed_chunks=info.get("processed_chunks", 0) if isinstance(info, dict) else 0,
        error_message=error_msg,
        created_at=(info.get("created_at") if isinstance(info, dict) else None) or datetime.now(timezone.utc),
    )


@router.get("/documents", response_model=list[DocumentResponse])
async def list_documents(
    department: str | None = None,
    page: int = 1,
    limit: int = 20,
    session: AsyncSession = Depends(get_session),
    current_user=Depends(require_role("moderator")),
) -> list[DocumentResponse]:
    repo = DocumentRepository(session)
    rows = await repo.list_active(
        department=department,
        offset=(page - 1) * limit,
        limit=limit,
    )
    return [
        DocumentResponse(
            id=str(d.id),
            title=d.title,
            source_path=d.source_path,
            file_type=d.file_type,
            department=d.department,
            version=d.version,
            file_hash=d.file_hash,
            file_size_bytes=d.file_size_bytes,
            is_active=d.is_active,
            chunk_count=count,
            created_at=d.created_at,
            updated_at=d.updated_at,
        )
        for d, count in rows
    ]


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: str,
    session: AsyncSession = Depends(get_session),
    current_user=Depends(require_role("moderator")),
) -> None:
    repo = DocumentRepository(session)
    doc = await repo.get(uuid.UUID(document_id))
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete from Elasticsearch
    from app.search.indexer import delete_document_chunks as es_delete
    await es_delete(document_id)

    # Soft-delete in PostgreSQL (cascades to chunks)
    await repo.soft_delete(uuid.UUID(document_id))
    logger.info("Deleted document %s", document_id)
