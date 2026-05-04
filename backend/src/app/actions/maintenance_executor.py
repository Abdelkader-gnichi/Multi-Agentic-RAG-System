"""
Maintenance failure report executor.
Posts a machine failure ticket to the mock maintenance API.
"""
from __future__ import annotations

import logging
import uuid

import httpx

from app.config.settings import settings
from app.models.action import ActionResult

logger = logging.getLogger(__name__)


async def report_machine_failure(
    user_id: str,
    machine_id: str,
    failure_description: str,
    severity: str,
    location: str,
    session_id: str | None = None,
) -> ActionResult:
    url = settings.mock_api.maintenance_report_url
    payload = {
        "machine_id": machine_id,
        "failure_description": failure_description,
        "severity": severity,
        "reporter_id": user_id,
        "location": location,
        "session_id": session_id,
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            ticket = data.get("ticket_number") or str(uuid.uuid4())[:8].upper()
            return ActionResult(
                success=True,
                message=f"Failure report submitted for machine {machine_id} — ticket #{ticket}",
                reference_id=ticket,
            )
    except httpx.HTTPError as exc:
        logger.error("Maintenance report failed: %s", exc)
        return ActionResult(
            success=False,
            message="Could not submit failure report. Please contact the maintenance team directly.",
        )
