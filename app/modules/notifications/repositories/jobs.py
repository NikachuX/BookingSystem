from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import and_, or_, select, update

from app.modules.notifications.models import NotificationJob


class JobRepository:
    def __init__(self, session):
        self.session = session

    async def add_many(self, payload, employees):
        self.session.add_all(
            [
                NotificationJob(
                    meeting_id=UUID(payload["meeting_id"]),
                    recipient_id=employee.id,
                    email=employee.email,
                    full_name=employee.full_name,
                    payload=dict(payload),
                )
                for employee in employees
            ]
        )
        await self.session.flush()

    async def cancel_pending(self, meeting_id, recipient_ids=None):
        stmt = update(NotificationJob).where(
            NotificationJob.meeting_id == meeting_id, NotificationJob.status.in_(["pending", "failed"])
        )
        if recipient_ids is not None:
            stmt = stmt.where(NotificationJob.recipient_id.in_(recipient_ids))
        await self.session.execute(stmt.values(status="cancelled"))

    async def refresh_pending(self, meeting_id, payload):
        await self.session.execute(
            update(NotificationJob)
            .where(
                NotificationJob.meeting_id == meeting_id, NotificationJob.status.in_(["pending", "failed"])
            )
            .values(payload=payload)
        )

    async def claim(self, lease_seconds):
        now = datetime.now(UTC)
        row = await self.session.scalar(
            select(NotificationJob)
            .where(
                or_(
                    and_(NotificationJob.status == "pending", NotificationJob.next_attempt_at <= now),
                    and_(NotificationJob.status == "processing", NotificationJob.locked_until <= now),
                )
            )
            .order_by(NotificationJob.next_attempt_at, NotificationJob.created_at, NotificationJob.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if row:
            row.status = "processing"
            row.claim_token = uuid4()
            row.locked_until = now + timedelta(seconds=lease_seconds)
            row.attempts += 1
            await self.session.flush()
        return row

    async def finish(self, job_id, token, **changes):
        await self.session.execute(
            update(NotificationJob)
            .where(
                NotificationJob.id == job_id,
                NotificationJob.claim_token == token,
                NotificationJob.status == "processing",
            )
            .values(**changes, claim_token=None, locked_until=None)
        )

    async def get(self, job_id, lock=False):
        q = select(NotificationJob).where(NotificationJob.id == job_id)
        return await self.session.scalar(q.with_for_update() if lock else q)

    async def list(self, limit=100, offset=0):
        return list(
            await self.session.scalars(
                select(NotificationJob)
                .order_by(NotificationJob.created_at.desc(), NotificationJob.id)
                .limit(limit)
                .offset(offset)
            )
        )
