"""
Action layer integration tests.

Tests SMTP send, leave booking, meeting scheduling, and audit log persistence.
Uses respx for HTTP mocks and aiosmtpd for a local SMTP server.
"""
from __future__ import annotations

import asyncio
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import respx
from httpx import Response

pytestmark = [pytest.mark.asyncio, pytest.mark.integration]

_USER_ID = str(uuid.uuid4())
_SESSION_ID = str(uuid.uuid4())


@pytest.mark.asyncio
async def test_send_email_success(mocker):
    """send_email executor returns success when SMTP send succeeds."""
    mocker.patch("aiosmtplib.send", new_callable=AsyncMock)

    from app.actions.smtp_executor import send_email
    result = await send_email(
        user_id=_USER_ID,
        subject="Test subject",
        body="Hello from the test suite",
        session_id=_SESSION_ID,
    )

    assert result.success is True
    assert "sent" in result.message.lower()


@pytest.mark.asyncio
async def test_send_email_fails_gracefully(mocker):
    """send_email executor returns failure on SMTP error."""
    mocker.patch("aiosmtplib.send", side_effect=Exception("SMTP connection refused"))

    from app.actions.smtp_executor import send_email
    result = await send_email(
        user_id=_USER_ID,
        subject="Test",
        body="Body",
    )

    assert result.success is False
    assert result.message != ""


@pytest.mark.asyncio
async def test_book_leave_success():
    """book_leave executor returns success with reference_id from mock API."""
    with respx.mock:
        respx.post("http://mock-hr-api:8080/leave").mock(
            return_value=Response(200, json={"booking_id": "LEAVE-001"})
        )
        from app.actions.booking_executor import book_leave
        result = await book_leave(
            user_id=_USER_ID,
            start_date="2026-06-01",
            end_date="2026-06-05",
            reason="Family vacation",
            session_id=_SESSION_ID,
        )

    assert result.success is True
    assert result.reference_id == "LEAVE-001"


@pytest.mark.asyncio
async def test_book_leave_api_failure_returns_graceful_error():
    """book_leave returns failure message when mock API is unreachable."""
    with respx.mock:
        respx.post("http://mock-hr-api:8080/leave").mock(
            return_value=Response(500, text="Internal Server Error")
        )
        from app.actions.booking_executor import book_leave
        result = await book_leave(
            user_id=_USER_ID,
            start_date="2026-06-01",
            end_date="2026-06-03",
            reason="Personal",
        )

    assert result.success is False


@pytest.mark.asyncio
async def test_report_machine_failure_success():
    """report_machine_failure returns ticket reference from mock API."""
    with respx.mock:
        respx.post("http://mock-maintenance-api:8080/failures").mock(
            return_value=Response(200, json={"ticket_number": "MNT-2026-042"})
        )
        from app.actions.maintenance_executor import report_machine_failure
        result = await report_machine_failure(
            user_id=_USER_ID,
            machine_id="PUMP-007",
            failure_description="Motor overheating, temperature alarm triggered",
            severity="high",
            location="Factory Floor B",
            session_id=_SESSION_ID,
        )

    assert result.success is True
    assert result.reference_id == "MNT-2026-042"


@pytest.mark.asyncio
async def test_audit_log_written_after_action(container_db_url, mocker):
    """Audit log entry is persisted to the DB after an action executes."""
    mocker.patch("aiosmtplib.send", new_callable=AsyncMock)
    mocker.patch.object(
        __import__("app.config.settings", fromlist=["settings"]).settings.database,
        "url",
        container_db_url,
    )

    from app.actions.audit_logger import log_action
    await log_action(
        user_id=_USER_ID,
        action_type="send_email",
        action_payload={"subject": "Test", "body": "Hello"},
        status="success",
        result_summary="Email sent successfully",
        latency_ms=42,
        session_id=_SESSION_ID,
    )

    # Verify the record was written
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from sqlalchemy import select, text
    engine = create_async_engine(container_db_url)
    Session = async_sessionmaker(bind=engine, expire_on_commit=False)
    async with Session() as session:
        result = await session.execute(
            text("SELECT action_type, status FROM action_logs WHERE session_id = :sid"),
            {"sid": _SESSION_ID},
        )
        row = result.fetchone()
    await engine.dispose()

    assert row is not None
    assert row[0] == "send_email"
    assert row[1] == "success"


@pytest.mark.asyncio
async def test_email_validator_blocks_external_domain(mocker):
    """validate_email_action raises 403 when body contains an external email."""
    mocker.patch.object(
        __import__("app.config.settings", fromlist=["settings"]).settings.rate_limit,
        "email_allowed_domains",
        "company.com",
    )
    # Re-build the property cache
    mocker.patch.object(
        __import__("app.config.settings", fromlist=["settings"]).settings.rate_limit,
        "allowed_email_domains",
        ["company.com"],
        create=True,
    )

    from fastapi import HTTPException
    from app.actions.validator import validate_email_action

    with pytest.raises(HTTPException) as exc_info:
        validate_email_action("Please send this to user@external-domain.com")

    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_leave_validator_rejects_inverted_dates():
    from fastapi import HTTPException
    from app.actions.validator import validate_leave_action

    with pytest.raises(HTTPException) as exc_info:
        validate_leave_action(start_date="2026-06-10", end_date="2026-06-01")

    assert exc_info.value.status_code == 400
