from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class DocumentCreate(BaseModel):
    title: str
    department: str | None = None
    tags: list[str] = []
    metadata: dict = {}


class DocumentResponse(BaseModel):
    id: str
    title: str
    source_path: str
    file_type: str
    department: str | None
    version: int
    file_hash: str
    file_size_bytes: int | None
    is_active: bool
    chunk_count: int = 0
    created_at: datetime
    updated_at: datetime


class IngestionJobResponse(BaseModel):
    job_id: str
    document_id: str | None
    status: str
    stage: str | None
    total_chunks: int | None
    processed_chunks: int
    error_message: str | None
    created_at: datetime
