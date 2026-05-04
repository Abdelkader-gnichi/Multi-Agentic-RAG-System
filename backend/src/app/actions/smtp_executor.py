from __future__ import annotations

import logging

import aiosmtplib
from email.mime.text import MIMEText

from app.config.settings import settings
from app.models.action import ActionResult

logger = logging.getLogger(__name__)


async def send_email(
    user_id: str,
    subject: str,
    body: str,
    to_email: str | None = None,
    session_id: str | None = None,
) -> ActionResult:
    cfg = settings.smtp
    recipient = to_email or cfg.from_address
    msg = MIMEText(body, "plain")
    msg["Subject"] = subject
    msg["From"] = cfg.from_address
    msg["To"] = recipient

    try:
        await aiosmtplib.send(
            msg,
            hostname=cfg.host,
            port=cfg.port,
            username=cfg.user,
            password=cfg.password_str,
            use_tls=cfg.use_tls,
            timeout=15,
        )
        logger.info("Email sent by user=%s session=%s", user_id, session_id)
        return ActionResult(success=True, message="Email sent successfully")
    except Exception as exc:
        logger.error("Email send failed: %s", exc)
        return ActionResult(success=False, message=f"Email failed: {exc}")
