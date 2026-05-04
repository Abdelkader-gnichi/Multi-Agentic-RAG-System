"""
Writes every action execution to the action_logs table.
Creates its own DB session so it can be called from any context
(supervisor graph nodes don't have access to the request-scoped session).
"""
from __future__ import annotations

import logging
import uuid

from app.db.models.action_log import ActionLog

logger = logging.getLogger(__name__)


async def log_action(
    user_id: str,
    action_type: str,
    action_payload: dict,
    status: str,
    result_summary: str | None = None,
    error_detail: str | None = None,
    latency_ms: int | None = None,
    session_id: str | None = None,
    ip_address: str | None = None,
) -> None:
    from app.db.session import AsyncSessionLocal
    try:
        async with AsyncSessionLocal() as db:
            log = ActionLog(
                user_id=uuid.UUID(user_id),
                session_id=session_id,
                action_type=action_type,
                action_payload=action_payload,
                result_summary=result_summary,
                status=status,
                error_detail=error_detail,
                latency_ms=latency_ms,
                ip_address=ip_address,
            )
            db.add(log)
            await db.commit()
    except Exception as exc:
        logger.warning("Failed to write action audit log: %s", exc)
