import asyncio

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.users.errors import AuthError
from app.modules.users.repositories.users import UserRepository
from app.modules.users.schemas import TokenResponse, UserLogin, UserRegister, UserResponse
from app.modules.users.security.passwords import create_password_hash, verify_password
from app.modules.users.security.tokens import create_jwt_token


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings):
        self.session = session
        self.settings = settings
        self.repo = UserRepository(session)

    async def register(self, data: UserRegister) -> UserResponse:
        password_hash = await asyncio.to_thread(create_password_hash, data.password)
        try:
            async with self.session.begin():
                if await self.repo.by_email(str(data.email)) is not None:
                    raise AuthError("email_conflict", "Пользователь с таким email уже зарегистрирован.", 409)
                user = await self.repo.create(
                    email=str(data.email), full_name=data.full_name, password_hash=password_hash
                )
                result = UserResponse.model_validate(user)
            return result
        except IntegrityError as exc:
            original = exc.orig.__cause__ or exc.orig
            if getattr(original, "constraint_name", None) in {"users_email_key", "uq_users_email_lower"}:
                raise AuthError(
                    "email_conflict", "Пользователь с таким email уже зарегистрирован.", 409
                ) from exc
            raise

    async def login(self, data: UserLogin) -> TokenResponse:
        async with self.session.begin():
            user = await self.repo.by_email(str(data.email))
            if user is None:
                raise AuthError("invalid_credentials", "Неверный email или пароль.", 401)
            user_data = UserResponse.model_validate(user)
            password_hash = user.password
        if not await asyncio.to_thread(verify_password, password_hash, data.password):
            raise AuthError("invalid_credentials", "Неверный email или пароль.", 401)
        return TokenResponse(
            token=create_jwt_token(
                user_id=str(user_data.id),
                email=user_data.email,
                role=user_data.role,
                settings=self.settings,
            )
        )

    async def get_user(self, user_id: str) -> UserResponse:
        async with self.session.begin():
            user = await self.repo.by_id(user_id)
            if user is None:
                raise AuthError("unauthorized", "Пользователь больше не существует.", 401)
            return UserResponse.model_validate(user)

    async def directory(self, search: str, limit: int, offset: int) -> list[UserResponse]:
        async with self.session.begin():
            return [UserResponse.model_validate(u) for u in await self.repo.directory(search, limit, offset)]

    async def lookup(self, ids: list[str]) -> list[UserResponse]:
        async with self.session.begin():
            return [UserResponse.model_validate(u) for u in await self.repo.lookup(ids)]
