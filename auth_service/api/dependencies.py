"""Сборка зависимостей для HTTP-обработчиков и проверка Bearer-токена."""

from collections.abc import AsyncIterator

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError
from sqlalchemy.ext.asyncio import AsyncSession

from auth_service.db.database import AsyncSessionLocal
from auth_service.repositories.users import UserRepository
from auth_service.security.tokens import decode_jwt_token
from auth_service.services.auth import AuthService


bearer_scheme = HTTPBearer(auto_error=False, bearerFormat="JWT")


async def get_session() -> AsyncIterator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        yield session


def get_user_service(session: AsyncSession = Depends(get_session)) -> AuthService:
    repo = UserRepository(session)
    return AuthService(repo)


def get_user_from_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Требуется Bearer-токен",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_jwt_token(credentials.credentials)
    except InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Невалидный токен",
            headers={"WWW-Authenticate": "Bearer"},
        )

    email = payload.get("email")
    if email is None:
        raise HTTPException(
            status_code=401,
            detail="Невалидный токен",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return email
