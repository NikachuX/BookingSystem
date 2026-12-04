"""Идемпотентное создание администратора и демонстрационного каталога."""

import asyncio
from uuid import NAMESPACE_DNS, uuid5

from app.core.config import get_settings
from app.core.database import database
from app.core.roles import Role
from app.modules.booking.models import Office, Room
from app.modules.users.repositories.users import UserRepository
from app.modules.users.security.passwords import create_password_hash


def stable(value):
    return uuid5(NAMESPACE_DNS, "mesto-demo:" + value)


async def main():
    cfg = get_settings()
    password_hash = await asyncio.to_thread(create_password_hash, cfg.admin_password.get_secret_value())
    async with database(cfg) as sessions, sessions() as session, session.begin():
        repo = UserRepository(session)
        if await repo.by_email(cfg.admin_email) is None:
            await repo.create(
                email=cfg.admin_email.lower(),
                full_name=cfg.admin_name,
                password_hash=password_hash,
                role=Role.ADMIN,
            )
        if cfg.demo_data:
            offices = [("head", "Главный офис", "Europe/Moscow"), ("north", "Северный офис", "Europe/Moscow")]
            for key, name, zone in offices:
                if await session.get(Office, stable(key)) is None:
                    session.add(Office(id=stable(key), name=name, timezone=zone))
            await session.flush()
            for i, (name, capacity, office) in enumerate(
                [
                    ("Атлас", 12, "head"),
                    ("Горизонт", 8, "head"),
                    ("Фокус", 4, "head"),
                    ("Орбита", 6, "head"),
                    ("Панорама", 16, "north"),
                    ("Диалог", 4, "north"),
                ]
            ):
                if await session.get(Room, stable("room:" + name)) is None:
                    session.add(
                        Room(
                            id=stable("room:" + name),
                            office_id=stable(office),
                            name=name,
                            capacity=capacity,
                            equipment=[
                                ["projector", "whiteboard", "screen", "video"],
                                ["tv", "whiteboard"],
                                ["screen"],
                                ["projector"],
                            ][i % 4],
                            is_active=True,
                        )
                    )


if __name__ == "__main__":
    asyncio.run(main())
