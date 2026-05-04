"""
LangChain tool definitions for all employee actions.
Each tool validates input then delegates to the appropriate executor.
"""
from __future__ import annotations

from langchain_core.tools import tool


@tool
async def send_email_tool(
    user_id: str,
    to_email: str,
    subject: str,
    body: str,
    session_id: str | None = None,
) -> dict:
    """Send an email to any recipient on behalf of the employee.
    to_email: recipient email address (required).
    subject: email subject line.
    body: full email body text."""
    from app.actions.validator import validate_email_action
    from app.actions.smtp_executor import send_email
    validate_email_action(body)
    result = await send_email(
        user_id=user_id, to_email=to_email,
        subject=subject, body=body, session_id=session_id,
    )
    return result.model_dump()


@tool
async def book_leave_tool(
    user_id: str,
    start_date: str,
    end_date: str,
    reason: str,
    session_id: str | None = None,
) -> dict:
    """Book a leave request (vacation/day off) for the employee. Dates must be YYYY-MM-DD."""
    from app.actions.validator import validate_leave_action
    from app.actions.booking_executor import book_leave
    validate_leave_action(start_date, end_date)
    result = await book_leave(
        user_id=user_id, start_date=start_date, end_date=end_date,
        reason=reason, session_id=session_id,
    )
    return result.model_dump()


@tool
async def schedule_meeting_tool(
    user_id: str,
    with_role: str,
    preferred_datetime: str,
    topic: str,
    session_id: str | None = None,
) -> dict:
    """Schedule a meeting with HR, supervisor, or manager. with_role must be hr/supervisor/manager/team_lead."""
    from app.actions.validator import validate_meeting_action
    from app.actions.calendar_executor import schedule_meeting
    validate_meeting_action(with_role)
    result = await schedule_meeting(
        user_id=user_id, with_role=with_role,
        preferred_datetime=preferred_datetime, topic=topic, session_id=session_id,
    )
    return result.model_dump()


@tool
async def report_machine_failure_tool(
    user_id: str,
    machine_id: str,
    failure_description: str,
    severity: str,
    location: str,
    session_id: str | None = None,
) -> dict:
    """Report a machine or equipment failure to the maintenance team. severity: low/medium/high/critical."""
    from app.actions.validator import validate_maintenance_action
    from app.actions.maintenance_executor import report_machine_failure
    validate_maintenance_action(severity)
    result = await report_machine_failure(
        user_id=user_id, machine_id=machine_id, failure_description=failure_description,
        severity=severity, location=location, session_id=session_id,
    )
    return result.model_dump()


TOOLS = [send_email_tool, book_leave_tool, schedule_meeting_tool, report_machine_failure_tool]
TOOL_MAP: dict[str, object] = {t.name: t for t in TOOLS}
