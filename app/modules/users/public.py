"""Публичный интерфейс модуля. Вызывается в транзакции прикладного сценария."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.repositories.users import UserRepository
from app.modules.users.services.directory import DirectoryService


@dataclass(frozen=True, slots=True)
class Employee:
    id: UUID
    email: str
    full_name: str


class UsersFacade:
    def __init__(self, session: AsyncSession):
        self.service = DirectoryService(UserRepository(session))

    async def ensure_exists(self, user_ids: list[UUID]) -> list[Employee]:
        rows = await self.service.resolve(user_ids)
        return [Employee(id=u.id, email=u.email, full_name=u.full_name) for u in rows]
