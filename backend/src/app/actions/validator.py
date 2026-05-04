"""
Pre-execution validation for actions.
Raises HTTPException(403) on violations so the API layer gets a clean error.
"""
from __future__ import annotations

import re
from datetime import date

from fastapi import HTTPException

from app.config.settings import settings

_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@([a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})")

_VALID_MEETING_ROLES = {"hr", "supervisor", "manager", "team_lead"}


def validate_email_action(body: str) -> None:
    """Ensure the email body does not reference external email addresses."""
    allowed = settings.rate_limit.allowed_email_domains
    if not allowed:
        return
    for match in _EMAIL_RE.finditer(body):
        domain = match.group(1).lower()
        if not any(domain == d or domain.endswith(f".{d}") for d in allowed):
            raise HTTPException(
                status_code=403,
                detail=f"External email address domain '{domain}' is not permitted.",
            )


def validate_leave_action(start_date: str, end_date: str) -> None:
    """Ensure the leave date range is valid."""
    try:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid date format: {exc}") from exc
    if end < start:
        raise HTTPException(status_code=400, detail="end_date must not be before start_date.")
    if (end - start).days > 90:
        raise HTTPException(status_code=400, detail="Leave requests cannot exceed 90 days.")


def validate_meeting_action(with_role: str) -> None:
    """Ensure the meeting target role is one of the approved roles."""
    if with_role.lower() not in _VALID_MEETING_ROLES:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot schedule meeting with role '{with_role}'. "
            f"Allowed roles: {sorted(_VALID_MEETING_ROLES)}",
        )


def validate_maintenance_action(severity: str) -> None:
    """Ensure severity is one of: low, medium, high, critical."""
    valid = {"low", "medium", "high", "critical"}
    if severity.lower() not in valid:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid severity '{severity}'. Must be one of: {sorted(valid)}",
        )
