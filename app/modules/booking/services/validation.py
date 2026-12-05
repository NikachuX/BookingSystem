from datetime import UTC, datetime

from app.core.errors import DomainError


def now_utc() -> datetime:
    return datetime.now(UTC)


def validate_period(starts_at: datetime, ends_at: datetime, *, future: bool = False) -> None:
    if starts_at >= ends_at:
        raise DomainError("invalid_period", "Начало должно быть раньше окончания.", 422)
    if future and starts_at <= now_utc():
        raise DomainError("meeting_in_past", "Встреча должна начинаться в будущем.", 422)
