from datetime import UTC, datetime

from app.core.errors import DomainError


class InvitationService:
    def __init__(self, repository):
        self.repository = repository

    async def enqueue(self, payload, employees):
        if employees:
            await self.repository.add_many(payload, employees)

    async def refresh_pending(self, meeting_id, payload):
        await self.repository.refresh_pending(meeting_id, payload)

    async def cancel_pending(self, meeting_id, recipient_ids=None):
        await self.repository.cancel_pending(meeting_id, recipient_ids)

    async def retry(self, job_id):
        job = await self.repository.get(job_id, lock=True)
        if job is None:
            raise DomainError("not_found", "Задание не найдено.", 404)
        if job.status != "failed":
            raise DomainError(
                "job_state_conflict", "Повторный запуск доступен только для failed-задания.", 409
            )
        if datetime.fromisoformat(job.payload["starts_at"]) <= datetime.now(UTC):
            raise DomainError("meeting_started", "Встреча уже началась.", 409)
        job.status, job.attempts, job.last_error = "pending", 0, None
        job.next_attempt_at = datetime.now(UTC)
