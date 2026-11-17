import jwt

from datetime import datetime, timedelta, timezone
from typing import Dict, Any

from auth_service.config import get_settings


settings = get_settings()

ACCESS_TOKEN_EXPIRE_MINUTES = 30

def create_jwt_token(data: Dict) -> str:
    now = datetime.now(timezone.utc)

    to_encode = data.copy()
    to_encode.update({
        "iat": now,
        "exp": now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    })

    return jwt.encode(
        to_encode,
        settings.secret_key.get_secret_value(),
        algorithm=settings.algorithm,
    )

def decode_jwt_token(token: str) -> dict[str, Any]:
    return jwt.decode(
        token,
        settings.secret_key.get_secret_value(),
        algorithms=[settings.algorithm],
        options={"require": ["exp", "iat"]},
    )