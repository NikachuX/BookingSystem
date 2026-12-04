from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.modules.users.models import User


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def by_email(self, email: str) -> User | None:
        return await self.session.scalar(select(User).where(func.lower(User.email) == email.lower()))

    async def by_id(self, user_id: str) -> User | None:
        return await self.session.get(User, UUID(str(user_id)))

    async def create(
        self, *, email: str, full_name: str, password_hash: str, role: Role = Role.EMPLOYEE
    ) -> User:
        user = User(email=email, full_name=full_name, password=password_hash, role=role)
        self.session.add(user)
        await self.session.flush()
        return user

    async def directory(self, search: str, limit: int, offset: int) -> list[User]:
        query = select(User)
        if search:
            escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            query = query.where(
                or_(
                    User.full_name.ilike(f"%{escaped}%", escape="\\"),
                    User.email.ilike(f"%{escaped}%", escape="\\"),
                )
            )
        return list(
            await self.session.scalars(query.order_by(User.full_name, User.id).limit(limit).offset(offset))
        )

    async def lookup(self, user_ids: list[str]) -> list[User]:
        return list(
            await self.session.scalars(
                select(User).where(User.id.in_([UUID(str(i)) for i in user_ids])).order_by(User.id)
            )
        )
