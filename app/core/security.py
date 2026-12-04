from dataclasses import dataclass
from uuid import UUID

import jwt

from app.core.config import Settings
from app.core.roles import Role


@dataclass(frozen=True, slots=True)
class CurrentUser:
    id: UUID
    role: Role


def decode_access_token(token: str, settings: Settings) -> CurrentUser:
    """Проверка общего JWT-контракта пользовательского модуля."""
    payload = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        options={"require": ["id", "role", "iat", "exp"]},
    )
    try:
        if any(type(payload[k]) not in (int, float) for k in ("iat", "exp")):
            raise ValueError
        if payload["exp"] <= payload["iat"]:
            raise ValueError
        return CurrentUser(id=UUID(payload["id"]), role=Role(payload["role"]))
    except (ValueError, TypeError, AttributeError):
        raise jwt.InvalidTokenError("Некорректные данные пользователя в токене") from None
