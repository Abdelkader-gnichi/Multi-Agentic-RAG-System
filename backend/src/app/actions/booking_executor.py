from __future__ import annotations

import logging
import uuid

import httpx

from app.config.settings import settings
from app.models.action import ActionResult

logger = logging.getLogger(__name__)


async def book_leave(
    user_id: str,
    start_date: str,
    end_date: str,
    reason: str,
    session_id: str | None = None,
) -> ActionResult:
    url = settings.mock_api.leave_booking_url
    payload = {
        "user_id": user_id,
        "start_date": start_date,
        "end_date": end_date,
        "reason": reason,
        "session_id": session_id,
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            return ActionResult(
                success=True,
                message="Leave request submitted — awaiting HR approval",
                reference_id=data.get("booking_id"),
            )
    except httpx.HTTPError as exc:
        logger.error("Leave booking failed: %s", exc)
        return ActionResult(
            success=False,
            message="Could not submit leave request. Please contact HR directly.",
        )
