import asyncio
import logging
import smtplib
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from typing import Protocol

from app.modules.notifications.repositories.jobs import JobRepository
from app.modules.notifications.services.rendering import render_invitation

logger = logging.getLogger(__name__)


class MailSender(Protocol):
    async def send(self, message: EmailMessage) -> None: ...


class DeliveryService:
    def __init__(self, sessions, settings, sender: MailSender):
        self.sessions, self.settings, self.sender = sessions, settings, sender

    async def process_one(self):
        async with self.sessions() as session, session.begin():
            job = await JobRepository(session).claim(self.settings.notification_lease_seconds)
        if job is None:
            return False
        now = datetime.now(UTC)
        changes = {}
        try:
            if datetime.fromisoformat(job.payload["starts_at"]) <= now:
                changes = {"status": "cancelled", "last_error": "Встреча уже началась."}
            elif job.attempts > self.settings.notification_max_attempts:
                changes = {
                    "status": "failed",
                    "last_error": "Лимит попыток исчерпан после восстановления обработчика.",
                }
            else:
                await self.sender.send(render_invitation(job, self.settings))
                changes = {"status": "sent", "sent_at": datetime.now(UTC), "last_error": None}
        except (OSError, smtplib.SMTPException, ValueError, KeyError) as exc:
            # В журнал и БД не записываются учётные данные или текст ответа провайдера.
            permanent = isinstance(exc, (ValueError, KeyError))
            if isinstance(exc, smtplib.SMTPRecipientsRefused):
                # SMTP может временно отклонить адрес (450/451), например при переполнении ящика.
                permanent = all(code >= 500 for code, _ in exc.recipients.values())
            if isinstance(exc, smtplib.SMTPResponseException) and exc.smtp_code >= 500:
                permanent = True
            failed = permanent or job.attempts >= self.settings.notification_max_attempts
            changes = {
                "status": "failed" if failed else "pending",
                "last_error": type(exc).__name__,
                "next_attempt_at": datetime.now(UTC) + timedelta(seconds=min(900, 2**job.attempts)),
            }
            logger.warning(
                "Invitation delivery failed job=%s attempt=%s type=%s",
                job.id,
                job.attempts,
                type(exc).__name__,
            )
        async with self.sessions() as session, session.begin():
            await JobRepository(session).finish(job.id, job.claim_token, **changes)
        return True

    async def run(self, stop: asyncio.Event):
        while not stop.is_set():
            try:
                if await self.process_one():
                    continue
            except Exception:
                logger.exception("Notification worker iteration failed")
            try:
                await asyncio.wait_for(stop.wait(), timeout=self.settings.notification_poll_seconds)
            except TimeoutError:
                pass
