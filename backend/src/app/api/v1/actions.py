from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.deps import DBSession
from app.auth import get_current_user
from app.models.action import ActionLogOut, ActionResult, EmailRequest, LeaveRequest, MaintenanceReportRequest, MeetingRequest

router = APIRouter(prefix="/actions", tags=["actions"])


@router.post("/email", response_model=ActionResult)
async def send_email(
    body: EmailRequest,
    current_user=Depends(get_current_user),
) -> ActionResult:
    from app.actions.smtp_executor import send_email as _send
    return await _send(
        user_id=current_user.user_id,
        subject=body.subject,
        body=body.body,
        session_id=body.session_id,
    )


@router.post("/book-off", response_model=ActionResult)
async def book_leave(
    body: LeaveRequest,
    current_user=Depends(get_current_user),
) -> ActionResult:
    from app.actions.booking_executor import book_leave as _book
    return await _book(
        user_id=current_user.user_id,
        start_date=str(body.start_date),
        end_date=str(body.end_date),
        reason=body.reason,
        session_id=body.session_id,
    )


@router.post("/schedule-meeting", response_model=ActionResult)
async def schedule_meeting(
    body: MeetingRequest,
    current_user=Depends(get_current_user),
) -> ActionResult:
    from app.actions.calendar_executor import schedule_meeting as _schedule
    return await _schedule(
        user_id=current_user.user_id,
        with_role=body.with_role,
        preferred_datetime=body.preferred_datetime.isoformat(),
        topic=body.topic,
        session_id=body.session_id,
    )


@router.post("/report-failure", response_model=ActionResult)
async def report_machine_failure(
    body: MaintenanceReportRequest,
    current_user=Depends(get_current_user),
) -> ActionResult:
    from app.actions.maintenance_executor import report_machine_failure as _report
    return await _report(
        user_id=current_user.user_id,
        machine_id=body.machine_id,
        failure_description=body.failure_description,
        severity=body.severity,
        location=body.location,
        session_id=body.session_id,
    )


@router.get("/history", response_model=list[ActionLogOut])
async def get_action_history(
    db: DBSession,
    current_user=Depends(get_current_user),
    limit: int = 50,
) -> list[ActionLogOut]:
    import uuid as _uuid
    from sqlalchemy import desc
    from app.db.models.action_log import ActionLog

    result = await db.execute(
        select(ActionLog)
        .where(ActionLog.user_id == _uuid.UUID(current_user.user_id))
        .order_by(desc(ActionLog.created_at))
        .limit(min(limit, 200))
    )
    logs = result.scalars().all()
    return [
        ActionLogOut(
            id=log.id,
            action_type=log.action_type,
            status=log.status,
            result_summary=log.result_summary,
            latency_ms=log.latency_ms,
            created_at=log.created_at,
        )
        for log in logs
    ]
