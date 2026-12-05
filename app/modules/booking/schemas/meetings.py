from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, field_validator, model_validator

from app.modules.booking.enums import MeetingStatus
from app.modules.booking.schemas.catalog import InputModel

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class MeetingFields(InputModel):
    @field_validator("starts_at", "ends_at", check_fields=False)
    @classmethod
    def utc(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(UTC) if value is not None else None

    @field_validator("participant_ids", check_fields=False)
    @classmethod
    def unique_participants(cls, value: list[UUID] | None) -> list[UUID] | None:
        if value is not None and len(set(value)) != len(value):
            raise ValueError("Участники не должны повторяться")
        return value

    @model_validator(mode="after")
    def valid_period(self) -> "MeetingFields":
        if self.starts_at is not None and self.ends_at is not None and self.starts_at >= self.ends_at:
            raise ValueError("starts_at должно быть раньше ends_at")
        return self


class MeetingCreate(MeetingFields):
    room_id: UUID
    title: Title
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    participant_ids: list[UUID] = Field(default_factory=list, max_length=9999)


class MeetingPatch(MeetingFields):
    room_id: UUID | None = None
    title: Title | None = None
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    participant_ids: list[UUID] | None = Field(default=None, max_length=9999)

    @model_validator(mode="after")
    def nonempty_patch(self) -> "MeetingPatch":
        if not self.model_fields_set or any(getattr(self, f) is None for f in self.model_fields_set):
            raise ValueError("Передайте хотя бы одно изменяемое поле; null недопустим")
        return self


class MeetingResponse(BaseModel):
    id: UUID
    room_id: UUID
    organizer_id: UUID
    title: str
    starts_at: datetime
    ends_at: datetime
    status: MeetingStatus
    created_at: datetime
    cancelled_at: datetime | None
    participant_ids: list[UUID]


class BusyInterval(BaseModel):
    starts_at: datetime
    ends_at: datetime
