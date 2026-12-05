import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import jwt
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.application import create_app
from app.core.config import Settings

ROOT = Path(__file__).resolve().parents[1]
TEST_SECRET = "booking-tests-secret-with-at-least-32-bytes"


@pytest.fixture(scope="session")
def database_url():
    value = os.getenv("TEST_DATABASE_URL")
    if not value:
        pytest.skip("Задайте TEST_DATABASE_URL для отдельной PostgreSQL БД с test в имени")
    url = make_url(value)
    if url.drivername != "postgresql+asyncpg" or "test" not in (url.database or "").lower():
        pytest.fail("Тестам разрешена только отдельная PostgreSQL БД с test в имени")
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=ROOT,
        check=True,
        env={**os.environ, "DATABASE_URL": value},
    )
    return value


@pytest_asyncio.fixture
async def app(database_url, identities):
    application = create_app(
        Settings(
            _env_file=None,
            database_url=database_url,
            secret_key=TEST_SECRET,
            notification_worker_enabled=False,
        )
    )
    async with application.router.lifespan_context(application):
        async with application.state.session_factory() as session:
            await session.execute(
                text(
                    "TRUNCATE users, meeting_participants, meetings, rooms, offices, notification_jobs CASCADE"
                )
            )
            from uuid import UUID

            from app.core.roles import Role
            from app.modules.users.models import User

            for name, identity in identities.items():
                session.add(
                    User(
                        id=UUID(identity),
                        email=f"{name}@example.test",
                        full_name=name,
                        password="fixture-hash-not-used",
                        role=Role.ADMIN if name == "admin" else Role.EMPLOYEE,
                    )
                )
            await session.commit()
        yield application


@pytest_asyncio.fixture
async def client(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test/api/booking/") as client:
        yield client


@pytest.fixture
def identities():
    return {name: str(uuid4()) for name in ("admin", "organizer", "participant", "outsider", "extra")}


@pytest.fixture
def headers(identities):
    def build(name="organizer", *, role=None, **overrides):
        now = datetime.now(UTC)
        payload = {
            "id": identities[name],
            "email": f"{name}@example.test",
            "role": role or ("admin" if name == "admin" else "employee"),
            "iat": now,
            "exp": now + timedelta(hours=1),
            **overrides,
        }
        return {"Authorization": "Bearer " + jwt.encode(payload, TEST_SECRET, algorithm="HS256")}

    return build


@pytest_asyncio.fixture
async def catalog(client, headers):
    office = await client.post(
        "/offices", json={"name": "Главный офис", "timezone": "Europe/Moscow"}, headers=headers("admin")
    )
    assert office.status_code == 201, office.text
    room = await client.post(
        "/rooms",
        json={
            "office_id": office.json()["id"],
            "name": "Переговорная",
            "capacity": 4,
            "equipment": ["projector", "whiteboard"],
        },
        headers=headers("admin"),
    )
    assert room.status_code == 201, room.text
    return {"office_id": office.json()["id"], "room_id": room.json()["id"]}


@pytest.fixture
def booking_payload(catalog, identities):
    start = datetime.now(UTC).replace(microsecond=0) + timedelta(days=2)
    return {
        "room_id": catalog["room_id"],
        "title": "Планирование",
        "starts_at": start.isoformat(),
        "ends_at": (start + timedelta(hours=1)).isoformat(),
        "participant_ids": [identities["participant"]],
    }


@pytest_asyncio.fixture
async def auth_client(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test/api/auth/") as client:
        yield client
