from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError, forbidden, not_found
from app.core.roles import Role
from app.core.security import CurrentUser
from app.modules.booking.repositories.meetings import MeetingRepository
from app.modules.booking.repositories.offices import OfficeRepository
from app.modules.booking.repositories.rooms import RoomRepository
from app.modules.booking.schemas.catalog import (
    OfficeCreate,
    OfficeResponse,
    RoomCreate,
    RoomPatch,
    RoomResponse,
)
from app.modules.booking.schemas.meetings import BusyInterval
from app.modules.booking.services.transactions import transaction
from app.modules.booking.services.validation import now_utc, validate_period


class CatalogService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.offices = OfficeRepository(session)
        self.rooms = RoomRepository(session)
        self.meetings = MeetingRepository(session)

    @staticmethod
    def require_admin(user: CurrentUser) -> None:
        if user.role != Role.ADMIN:
            raise forbidden()

    async def list_offices(self, limit: int, offset: int) -> list[OfficeResponse]:
        async with transaction(self.session):
            return [OfficeResponse.model_validate(o) for o in await self.offices.list_offices(limit, offset)]

    async def create_office(self, data: OfficeCreate, user: CurrentUser) -> OfficeResponse:
        self.require_admin(user)
        async with transaction(self.session):
            office = await self.offices.create(**data.model_dump())
            result = OfficeResponse.model_validate(office)
        return result

    async def list_rooms(
        self,
        user: CurrentUser,
        *,
        office_id: UUID | None,
        include_inactive: bool,
        limit: int,
        offset: int,
    ) -> list[RoomResponse]:
        if include_inactive:
            self.require_admin(user)
        async with transaction(self.session):
            if office_id is not None and await self.offices.get(office_id) is None:
                raise not_found("Офис")
            return [
                RoomResponse.model_validate(r)
                for r in await self.rooms.list_rooms(
                    office_id=office_id, include_inactive=include_inactive, limit=limit, offset=offset
                )
            ]

    async def get_room(self, room_id: UUID) -> RoomResponse:
        async with transaction(self.session):
            room = await self.rooms.get(room_id)
            if room is None:
                raise not_found("Зал")
            return RoomResponse.model_validate(room)

    async def create_room(self, data: RoomCreate, user: CurrentUser) -> RoomResponse:
        self.require_admin(user)
        async with transaction(self.session):
            if await self.offices.get(data.office_id) is None:
                raise not_found("Офис")
            room = await self.rooms.create(**data.model_dump())
            result = RoomResponse.model_validate(room)
        return result

    async def update_room(self, room_id: UUID, data: RoomPatch, user: CurrentUser) -> RoomResponse:
        self.require_admin(user)
        async with transaction(self.session):
            # Эксклюзивная блокировка согласована с FOR SHARE при бронировании.
            room = await self.rooms.get(room_id, lock="exclusive")
            if room is None:
                raise not_found("Зал")
            if data.capacity is not None and data.capacity < room.capacity:
                if await self.meetings.has_excess_attendance(room_id, data.capacity, now_utc()):
                    raise DomainError(
                        "capacity_conflict",
                        "В зале есть текущие или будущие встречи с большим числом участников.",
                    )
            for key, value in data.model_dump(exclude_unset=True).items():
                setattr(room, key, value)
            await self.session.flush()
            result = RoomResponse.model_validate(room)
        return result

    async def available(
        self,
        *,
        office_id: UUID,
        starts_at: datetime,
        ends_at: datetime,
        min_capacity: int,
        equipment: list[str],
        limit: int,
        offset: int,
    ) -> list[RoomResponse]:
        validate_period(starts_at, ends_at, future=True)
        async with transaction(self.session):
            if await self.offices.get(office_id) is None:
                raise not_found("Офис")
            return [
                RoomResponse.model_validate(r)
                for r in await self.rooms.available(
                    office_id=office_id,
                    starts_at=starts_at,
                    ends_at=ends_at,
                    min_capacity=min_capacity,
                    equipment=equipment,
                    limit=limit,
                    offset=offset,
                )
            ]

    async def schedule(self, room_id: UUID, starts_at: datetime, ends_at: datetime) -> list[BusyInterval]:
        validate_period(starts_at, ends_at)
        async with transaction(self.session):
            if await self.rooms.get(room_id) is None:
                raise not_found("Зал")
            rows = await self.meetings.schedule(room_id, starts_at, ends_at)
            # Нет названий, UUID встречи и персональных данных посторонних участников.
            return [BusyInterval(starts_at=r.starts_at, ends_at=r.ends_at) for r in rows]
