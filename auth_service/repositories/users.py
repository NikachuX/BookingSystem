from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from auth_service.schemas import UserRegister
from auth_service.db.models import User

class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_user(self, data: UserRegister) -> User:
        user = User(**data.model_dump())
        self.session.add(user)
        await self.session.commit()
        return user

    async def get_user_by_email(self, email: str) -> User | None:
        result = await self.session.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()