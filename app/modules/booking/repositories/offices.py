from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.booking.models import Office


class OfficeRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, office_id: UUID) -> Office | None:
        return await self.session.get(Office, office_id)

    async def list_offices(self, limit: int, offset: int) -> list[Office]:
        result = await self.session.scalars(
            select(Office).order_by(Office.name, Office.id).limit(limit).offset(offset)
        )
        return list(result)

    async def create(self, *, name: str, timezone: str) -> Office:
        office = Office(name=name, timezone=timezone)
        self.session.add(office)
        await self.session.flush()
        return office
