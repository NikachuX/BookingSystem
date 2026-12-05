from contextlib import asynccontextmanager

from sqlalchemy.exc import IntegrityError

from app.core.errors import DomainError
from app.core.transactions import constraint_name
from app.core.transactions import transaction as unit_of_work


@asynccontextmanager
async def transaction(session):
    try:
        async with unit_of_work(session):
            yield
    except IntegrityError as exc:
        name = constraint_name(exc)
        if name == "meetings_no_room_overlap":
            raise DomainError("room_time_conflict", "Зал уже занят в выбранное время.") from exc
        if name == "uq_rooms_office_name":
            raise DomainError("room_name_conflict", "Зал с таким именем уже есть в этом офисе.") from exc
        raise
