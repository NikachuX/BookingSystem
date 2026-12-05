from datetime import datetime
from uuid import UUID

from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.booking.enums import MeetingStatus
from app.modules.booking.models import Meeting, MeetingParticipant


class MeetingRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, meeting_id: UUID, *, lock: bool = False) -> Meeting | None:
        query = select(Meeting).where(Meeting.id == meeting_id).options(selectinload(Meeting.participants))
        if lock:
            query = query.with_for_update(of=Meeting)
        return await self.session.scalar(query)

    async def create(self, *, participant_ids: list[UUID], **values) -> Meeting:
        meeting = Meeting(**values, participants=[MeetingParticipant(user_id=i) for i in participant_ids])
        self.session.add(meeting)
        await self.session.flush()
        return meeting

    async def replace_participants(self, meeting: Meeting, user_ids: list[UUID]) -> None:
        # Сохраняем существующие объекты: не удаляем и не вставляем тот же PK за один flush.
        existing = {p.user_id: p for p in meeting.participants}
        meeting.participants = [
            existing[i] if i in existing else MeetingParticipant(user_id=i) for i in user_ids
        ]

    async def list_for_user(
        self,
        *,
        user_id: UUID,
        starts_at: datetime | None,
        ends_at: datetime | None,
        status: MeetingStatus | None,
        limit: int,
        offset: int,
    ) -> list[Meeting]:
        participates = exists(
            select(MeetingParticipant.meeting_id).where(
                MeetingParticipant.meeting_id == Meeting.id, MeetingParticipant.user_id == user_id
            )
        )
        query = (
            select(Meeting)
            .where(or_(Meeting.organizer_id == user_id, participates))
            .options(selectinload(Meeting.participants))
        )
        if starts_at is not None:
            query = query.where(Meeting.ends_at > starts_at)
        if ends_at is not None:
            query = query.where(Meeting.starts_at < ends_at)
        if status is not None:
            query = query.where(Meeting.status == status)
        return list(
            await self.session.scalars(
                query.order_by(Meeting.starts_at, Meeting.id).limit(limit).offset(offset)
            )
        )

    async def schedule(self, room_id: UUID, starts_at: datetime, ends_at: datetime):
        return (
            await self.session.execute(
                select(Meeting.starts_at, Meeting.ends_at)
                .where(
                    Meeting.room_id == room_id,
                    Meeting.status == MeetingStatus.CONFIRMED,
                    Meeting.starts_at < ends_at,
                    Meeting.ends_at > starts_at,
                )
                .order_by(Meeting.starts_at)
            )
        ).all()

    async def has_excess_attendance(self, room_id: UUID, capacity: int, now: datetime) -> bool:
        count = (
            select(func.count())
            .select_from(MeetingParticipant)
            .where(MeetingParticipant.meeting_id == Meeting.id)
            .scalar_subquery()
        )
        return bool(
            await self.session.scalar(
                select(
                    exists(
                        select(Meeting.id).where(
                            Meeting.room_id == room_id,
                            Meeting.status == MeetingStatus.CONFIRMED,
                            Meeting.ends_at > now,
                            count + 1 > capacity,
                        )
                    )
                )
            )
        )
