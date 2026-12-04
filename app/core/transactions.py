from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession


def constraint_name(exc: IntegrityError) -> str | None:
    current: BaseException | None = exc.orig
    while current is not None:
        name = getattr(current, "constraint_name", None)
        if name:
            return name
        current = current.__cause__
    return None


@asynccontextmanager
async def transaction(session: AsyncSession) -> AsyncIterator[None]:
    async with session.begin():
        yield
