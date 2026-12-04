from collections.abc import AsyncIterator
from typing import Annotated

import jwt
from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError
from app.core.security import CurrentUser, decode_access_token

bearer = HTTPBearer(auto_error=False, description="JWT рабочего аккаунта")


async def current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> CurrentUser:
    if credentials is None:
        raise DomainError("unauthorized", "Требуется access token Bearer.", 401)
    try:
        return decode_access_token(credentials.credentials, request.app.state.settings)
    except jwt.InvalidTokenError:
        raise DomainError("unauthorized", "Токен недействителен или истёк.", 401) from None


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.session_factory() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]
UserDep = Annotated[CurrentUser, Depends(current_user)]


class Pagination:
    def __init__(
        self,
        limit: Annotated[int, Query(ge=1, le=200)] = 100,
        offset: Annotated[int, Query(ge=0)] = 0,
    ):
        self.limit = limit
        self.offset = offset


PageDep = Annotated[Pagination, Depends()]
