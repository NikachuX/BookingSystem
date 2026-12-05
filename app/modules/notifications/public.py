from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.modules.notifications.repositories.jobs import JobRepository
from app.modules.notifications.services.invitations import InvitationService


@dataclass(frozen=True, slots=True)
class MeetingInfo:
    id: UUID
    title: str
    starts_at: datetime
    ends_at: datetime
    room: str
    office: str
    timezone: str

    def payload(self):
        return {
            "meeting_id": str(self.id),
            "title": self.title,
            "starts_at": self.starts_at.isoformat(),
            "ends_at": self.ends_at.isoformat(),
            "room": self.room,
            "office": self.office,
            "timezone": self.timezone,
        }


class NotificationsFacade:
    def __init__(self, session):
        self.service = InvitationService(JobRepository(session))

    async def invite(self, meeting, employees):
        await self.service.enqueue(meeting.payload(), employees)

    async def refresh_pending(self, meeting):
        await self.service.refresh_pending(meeting.id, meeting.payload())

    async def cancel_pending(self, meeting_id, recipient_ids=None):
        await self.service.cancel_pending(meeting_id, recipient_ids)
