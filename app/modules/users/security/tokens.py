from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import Settings
from app.core.roles import Role


def create_jwt_token(*, user_id: str, email: str, role: Role, settings: Settings) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "id": user_id,
            "email": email,
            "role": role.value,
            "iat": now,
            "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
        },
        settings.secret_key.get_secret_value(),
        algorithm=settings.algorithm,
    )
