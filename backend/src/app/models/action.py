from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel


class EmailRequest(BaseModel):
    to_supervisor: bool = True
    subject: str
    body: str
    session_id: str | None = None


class LeaveRequest(BaseModel):
    start_date: date
    end_date: date
    reason: str
    session_id: str | None = None


class MeetingRequest(BaseModel):
    with_role: str  # "hr" | "supervisor"
    preferred_datetime: datetime
    topic: str
    session_id: str | None = None


class MaintenanceReportRequest(BaseModel):
    machine_id: str
    failure_description: str
    severity: str  # low | medium | high | critical
    location: str
    session_id: str | None = None


class ActionResult(BaseModel):
    success: bool
    message: str
    reference_id: str | None = None


class ActionLogOut(BaseModel):
    id: uuid.UUID
    action_type: str
    status: str
    result_summary: str | None
    reference_id: str | None = None
    latency_ms: int | None
    created_at: datetime
