"""Создание таблиц для текущего прототипа. Миграции подключим отдельно."""

from auth_service.db import models
from auth_service.db.database import Base, engine


async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
