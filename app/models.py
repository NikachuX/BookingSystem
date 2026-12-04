"""Регистрация моделей на уровне сборки приложения."""

from app.modules.booking.models import Meeting, MeetingParticipant, Office, Room
from app.modules.notifications.models import NotificationJob
from app.modules.users.models import User

__all__ = ["User", "Office", "Room", "Meeting", "MeetingParticipant", "NotificationJob"]
