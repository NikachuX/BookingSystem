from collections.abc import AsyncIterator
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.modules.users.errors import AuthError
from app.modules.users.services.auth import AuthService

bearer = HTTPBearer(auto_error=False, bearerFormat="JWT")


async def session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.session_factory() as value:
        yield value


async def service(request: Request, db: Annotated[AsyncSession, Depends(session)]) -> AuthService:
    return AuthService(db, request.app.state.settings)


async def current_user_id(
    request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> str:
    if credentials is not None:
        try:
            return str(decode_access_token(credentials.credentials, request.app.state.settings).id)
        except jwt.InvalidTokenError:
            pass
    raise AuthError("unauthorized", "Войдите в аккаунт, чтобы продолжить.", 401)


ServiceDep = Annotated[AuthService, Depends(service)]
UserIdDep = Annotated[str, Depends(current_user_id)]
