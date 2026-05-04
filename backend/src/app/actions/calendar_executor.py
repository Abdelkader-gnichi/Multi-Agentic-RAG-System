from __future__ import annotations

import logging

import httpx

from app.config.settings import settings
from app.models.action import ActionResult

logger = logging.getLogger(__name__)


async def schedule_meeting(
    user_id: str,
    with_role: str,
    preferred_datetime: str,
    topic: str,
    session_id: str | None = None,
) -> ActionResult:
    url = settings.mock_api.meeting_booking_url
    payload = {
        "user_id": user_id,
        "with_role": with_role,
        "preferred_datetime": preferred_datetime,
        "topic": topic,
        "session_id": session_id,
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            confirmed = data.get("confirmed_datetime", "pending confirmation")
            return ActionResult(
                success=True,
                message=f"Meeting scheduled with {with_role} — {confirmed}",
                reference_id=data.get("meeting_id"),
            )
    except httpx.HTTPError as exc:
        logger.error("Meeting scheduling failed: %s", exc)
        return ActionResult(
            success=False,
            message="Could not schedule meeting. Please contact the relevant team directly.",
        )
