from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError, forbidden, not_found
from app.core.roles import Role
from app.core.security import CurrentUser
from app.modules.booking.enums import MeetingStatus
from app.modules.booking.models import Meeting
from app.modules.booking.repositories.meetings import MeetingRepository
from app.modules.booking.repositories.offices import OfficeRepository
from app.modules.booking.repositories.rooms import RoomRepository
from app.modules.booking.schemas.meetings import MeetingCreate, MeetingPatch, MeetingResponse
from app.modules.booking.services.transactions import transaction
from app.modules.booking.services.validation import now_utc, validate_period
from app.modules.notifications.public import MeetingInfo, NotificationsFacade
from app.modules.users.public import UsersFacade


def meeting_response(meeting: Meeting) -> MeetingResponse:
    return MeetingResponse(
        id=meeting.id,
        room_id=meeting.room_id,
        organizer_id=meeting.organizer_id,
        title=meeting.title,
        starts_at=meeting.starts_at,
        ends_at=meeting.ends_at,
        status=meeting.status,
        created_at=meeting.created_at,
        cancelled_at=meeting.cancelled_at,
        participant_ids=sorted((p.user_id for p in meeting.participants), key=str),
    )


class MeetingService:
    def __init__(self, session: AsyncSession, directory: UsersFacade, notifications: NotificationsFacade):
        self.session = session
        self.meetings = MeetingRepository(session)
        self.rooms = RoomRepository(session)
        self.directory = directory
        self.notifications = notifications
        self.offices = OfficeRepository(session)

    @staticmethod
    def require_visible(meeting: Meeting, user: CurrentUser) -> None:
        if (
            user.role != Role.ADMIN
            and meeting.organizer_id != user.id
            and all(p.user_id != user.id for p in meeting.participants)
        ):
            raise not_found("Встреча")

    @classmethod
    def require_editable(cls, meeting: Meeting, user: CurrentUser) -> None:
        cls.require_visible(meeting, user)
        if user.role != Role.ADMIN and meeting.organizer_id != user.id:
            raise forbidden()

    async def validate_room(
        self, room_id: UUID, organizer_id: UUID, participants: list[UUID], *, require_active: bool = True
    ) -> None:
        if organizer_id in participants:
            raise DomainError("organizer_in_participants", "Организатор уже учтён отдельно.", 422)
        # Параллельные бронирования могут держать SHARE одновременно.
        # Изменение вместимости/активности ждёт их завершения через FOR UPDATE.
        room = await self.rooms.get(room_id, lock="shared")
        if room is None:
            raise not_found("Зал")
        if require_active and not room.is_active:
            raise DomainError("room_inactive", "Зал недоступен для бронирования.")
        if len(participants) + 1 > room.capacity:
            raise DomainError(
                "room_capacity_exceeded", "Число участников вместе с организатором больше вместимости зала."
            )

    async def create(self, data: MeetingCreate, user: CurrentUser) -> MeetingResponse:
        validate_period(data.starts_at, data.ends_at, future=True)
        async with transaction(self.session):
            employees = await self.directory.ensure_exists(data.participant_ids)
            await self.validate_room(data.room_id, user.id, data.participant_ids)
            # Повторяем проверку после ожидания блокировки комнаты.
            validate_period(data.starts_at, data.ends_at, future=True)
            meeting = await self.meetings.create(
                **data.model_dump(), organizer_id=user.id, status=MeetingStatus.CONFIRMED
            )
            await self.notifications.invite(await self.invitation_info(meeting), employees)
            result = meeting_response(meeting)
        return result

    async def invitation_info(self, meeting):
        room = await self.rooms.get(meeting.room_id)
        office = await self.offices.get(room.office_id)
        return MeetingInfo(
            id=meeting.id,
            title=meeting.title,
            starts_at=meeting.starts_at,
            ends_at=meeting.ends_at,
            room=room.name,
            office=office.name,
            timezone=office.timezone,
        )

    async def get(self, meeting_id: UUID, user: CurrentUser) -> MeetingResponse:
        async with transaction(self.session):
            meeting = await self.meetings.get(meeting_id)
            if meeting is None:
                raise not_found("Встреча")
            self.require_visible(meeting, user)
            return meeting_response(meeting)

    async def list_mine(
        self,
        user: CurrentUser,
        *,
        starts_at: datetime | None,
        ends_at: datetime | None,
        status: MeetingStatus | None,
        limit: int,
        offset: int,
    ) -> list[MeetingResponse]:
        if starts_at is not None and ends_at is not None:
            validate_period(starts_at, ends_at)
        async with transaction(self.session):
            return [
                meeting_response(m)
                for m in await self.meetings.list_for_user(
                    user_id=user.id,
                    starts_at=starts_at,
                    ends_at=ends_at,
                    status=status,
                    limit=limit,
                    offset=offset,
                )
            ]

    async def update(self, meeting_id: UUID, data: MeetingPatch, user: CurrentUser) -> MeetingResponse:
        async with transaction(self.session):
            meeting = await self.meetings.get(meeting_id, lock=True)
            if meeting is None:
                raise not_found("Встреча")
            self.require_editable(meeting, user)
            self.require_upcoming(meeting)
            old_ids = {p.user_id for p in meeting.participants}
            employees = (
                await self.directory.ensure_exists(data.participant_ids)
                if data.participant_ids is not None
                else []
            )
            changes = data.model_dump(exclude_unset=True)
            room_id = changes.get("room_id", meeting.room_id)
            participants = changes.get("participant_ids", [p.user_id for p in meeting.participants])
            start = changes.get("starts_at", meeting.starts_at)
            end = changes.get("ends_at", meeting.ends_at)
            validate_period(start, end, future=True)
            # В неактивном зале можно править описание и состав уже существующей встречи.
            # Перенос времени или смена зала требуют активного зала.
            changes_booking = any(k in changes for k in ("room_id", "starts_at", "ends_at"))
            await self.validate_room(
                room_id, meeting.organizer_id, participants, require_active=changes_booking
            )
            self.require_upcoming(meeting)
            validate_period(start, end, future=True)
            for key, value in changes.items():
                if key != "participant_ids":
                    setattr(meeting, key, value)
            if "participant_ids" in changes:
                await self.meetings.replace_participants(meeting, participants)
            await self.session.flush()
            info = await self.invitation_info(meeting)
            await self.notifications.cancel_pending(meeting.id, old_ids - set(participants))
            await self.notifications.refresh_pending(info)
            await self.notifications.invite(info, [e for e in employees if e.id not in old_ids])
            result = meeting_response(meeting)
        return result

    @staticmethod
    def require_upcoming(meeting: Meeting) -> None:
        if meeting.status != MeetingStatus.CONFIRMED:
            raise DomainError("meeting_cancelled", "Отменённую встречу нельзя изменять.")
        if meeting.starts_at <= now_utc():
            raise DomainError("meeting_started", "Встреча уже началась: изменение и отмена недоступны.")

    async def cancel(self, meeting_id: UUID, user: CurrentUser) -> None:
        async with transaction(self.session):
            meeting = await self.meetings.get(meeting_id, lock=True)
            if meeting is None:
                raise not_found("Встреча")
            self.require_editable(meeting, user)
            if meeting.status == MeetingStatus.CANCELLED:
                return
            self.require_upcoming(meeting)
            meeting.status = MeetingStatus.CANCELLED
            meeting.cancelled_at = now_utc()
            await self.notifications.cancel_pending(meeting.id)
            await self.session.flush()
