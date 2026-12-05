from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import decode_access_token
from app.modules.booking.schemas.catalog import OfficeCreate, RoomPatch
from app.modules.booking.schemas.meetings import MeetingCreate


def test_bad_timezone_and_null_patch():
    with pytest.raises(ValidationError):
        OfficeCreate(name="Office", timezone="Not/AZone")
    with pytest.raises(ValidationError):
        RoomPatch(capacity=None)


def test_requires_timezone_and_positive_period():
    start = datetime.now(UTC) + timedelta(days=1)
    with pytest.raises(ValidationError):
        MeetingCreate(room_id=uuid4(), title="X", starts_at=start, ends_at=start)
    with pytest.raises(ValidationError):
        MeetingCreate(
            room_id=uuid4(),
            title="X",
            starts_at=start.replace(tzinfo=None),
            ends_at=start + timedelta(hours=1),
        )


def test_original_auth_claims_and_wrong_signature():
    key = "unit-test-key-long-enough-for-hs256"
    settings = Settings(_env_file=None, database_url="postgresql+asyncpg://unused/unused", secret_key=key)
    user_id = str(uuid4())
    now = datetime.now(UTC)
    payload = {
        "id": user_id,
        "role": "employee",
        "email": "user@example.test",
        "iat": now,
        "exp": now + timedelta(minutes=30),
    }
    token = jwt.encode(payload, key, algorithm="HS256")
    assert str(decode_access_token(token, settings).id) == user_id
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(
            jwt.encode(payload, "different-secret-long-enough-for-hs256", algorithm="HS256"), settings
        )
    payload.pop("id")
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(jwt.encode(payload, key, algorithm="HS256"), settings)
