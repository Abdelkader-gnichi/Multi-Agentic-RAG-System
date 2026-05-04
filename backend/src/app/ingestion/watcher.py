"""
Watchdog-based file system observer for automatic KB ingestion.
Monitors KB_WATCH_DIR and triggers Celery ingestion tasks on file changes.
"""
from __future__ import annotations

import hashlib
import logging
import os
import time

from watchdog.events import FileCreatedEvent, FileDeletedEvent, FileModifiedEvent, FileSystemEventHandler
from watchdog.observers import Observer

from app.config.settings import settings

logger = logging.getLogger(__name__)

SUPPORTED_EXTS = {".pdf", ".docx", ".txt", ".md"}


def _hash_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class KBEventHandler(FileSystemEventHandler):
    def __init__(self, debounce_seconds: float = 2.0) -> None:
        self._debounce = debounce_seconds
        self._last_seen: dict[str, float] = {}

    def _is_debounced(self, path: str) -> bool:
        now = time.monotonic()
        last = self._last_seen.get(path, 0)
        if now - last < self._debounce:
            return True
        self._last_seen[path] = now
        return False

    def _is_supported(self, path: str) -> bool:
        return os.path.splitext(path)[1].lower() in SUPPORTED_EXTS

    def on_created(self, event: FileCreatedEvent) -> None:
        if event.is_directory or not self._is_supported(event.src_path):
            return
        if self._is_debounced(event.src_path):
            return
        logger.info("KB watcher: new file detected: %s", event.src_path)
        self._enqueue(event.src_path)

    def on_modified(self, event: FileModifiedEvent) -> None:
        if event.is_directory or not self._is_supported(event.src_path):
            return
        if self._is_debounced(event.src_path):
            return
        logger.info("KB watcher: file modified: %s", event.src_path)
        self._enqueue(event.src_path)

    def on_deleted(self, event: FileDeletedEvent) -> None:
        if event.is_directory:
            return
        logger.info("KB watcher: file deleted: %s", event.src_path)
        # Cannot hash a deleted file — look up by path and delete
        from app.ingestion.tasks import delete_document_by_path_task
        delete_document_by_path_task.delay(file_path=event.src_path)

    def _enqueue(self, path: str) -> None:
        try:
            file_hash = _hash_file(path)
            title = os.path.splitext(os.path.basename(path))[0]
            from app.ingestion.tasks import ingest_document_task
            ingest_document_task.delay(
                file_path=path,
                file_hash=file_hash,
                title=title,
                department=None,
                uploaded_by=None,
            )
            logger.info("Queued ingestion for %s (hash=%s)", path, file_hash[:8])
        except Exception as exc:
            logger.error("Failed to enqueue ingestion for %s: %s", path, exc)


def start_watcher() -> Observer:
    watch_dir = settings.kb_watcher.watch_dir
    os.makedirs(watch_dir, exist_ok=True)
    handler = KBEventHandler(debounce_seconds=settings.kb_watcher.debounce_seconds)
    observer = Observer()
    observer.schedule(handler, path=watch_dir, recursive=False)
    observer.start()
    logger.info("KB file watcher started on %s", watch_dir)
    return observer
