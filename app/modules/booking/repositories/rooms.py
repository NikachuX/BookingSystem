from datetime import datetime
from uuid import UUID

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.booking.enums import MeetingStatus
from app.modules.booking.models import Meeting, Room


class RoomRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, room_id: UUID, *, lock: str | None = None) -> Room | None:
        query = select(Room).where(Room.id == room_id)
        if lock == "shared":
            query = query.with_for_update(read=True)
        elif lock == "exclusive":
            query = query.with_for_update()
        return await self.session.scalar(query)

    async def list_rooms(
        self, *, office_id: UUID | None, include_inactive: bool, limit: int, offset: int
    ) -> list[Room]:
        query = select(Room)
        if office_id is not None:
            query = query.where(Room.office_id == office_id)
        if not include_inactive:
            query = query.where(Room.is_active.is_(True))
        return list(
            await self.session.scalars(query.order_by(Room.name, Room.id).limit(limit).offset(offset))
        )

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
    ) -> list[Room]:
        busy = exists(
            select(Meeting.id).where(
                Meeting.room_id == Room.id,
                Meeting.status == MeetingStatus.CONFIRMED,
                Meeting.starts_at < ends_at,
                Meeting.ends_at > starts_at,
            )
        )
        query = select(Room).where(
            Room.office_id == office_id,
            Room.is_active.is_(True),
            Room.capacity >= min_capacity,
            ~busy,
        )
        if equipment:
            query = query.where(Room.equipment.contains(equipment))
        return list(
            await self.session.scalars(
                query.order_by(Room.capacity, Room.name, Room.id).limit(limit).offset(offset)
            )
        )

    async def create(self, **values) -> Room:
        room = Room(**values)
        self.session.add(room)
        await self.session.flush()
        return room
