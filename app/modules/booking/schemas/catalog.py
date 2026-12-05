from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
EquipmentName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OfficeCreate(InputModel):
    name: Name
    timezone: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]

    @field_validator("timezone")
    @classmethod
    def timezone_exists(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Укажите часовой пояс IANA, например Europe/Moscow") from None
        return value


class OfficeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    timezone: str


class EquipmentMixin(InputModel):
    @field_validator("equipment", check_fields=False)
    @classmethod
    def unique_equipment(cls, value: list[str] | None) -> list[str] | None:
        if value is not None and len(set(value)) != len(value):
            raise ValueError("Оборудование не должно повторяться")
        return value


class RoomCreate(EquipmentMixin):
    office_id: UUID
    name: Name
    capacity: int = Field(gt=0, le=10000, strict=True)
    equipment: list[EquipmentName] = Field(default_factory=list, max_length=100)


class RoomPatch(EquipmentMixin):
    name: Name | None = None
    capacity: int | None = Field(default=None, gt=0, le=10000, strict=True)
    equipment: list[EquipmentName] | None = Field(default=None, max_length=100)
    is_active: bool | None = Field(default=None, strict=True)

    @model_validator(mode="after")
    def nonempty_patch(self) -> "RoomPatch":
        if not self.model_fields_set or any(getattr(self, f) is None for f in self.model_fields_set):
            raise ValueError("Передайте хотя бы одно изменяемое поле; null недопустим")
        return self


class RoomResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    office_id: UUID
    name: str
    capacity: int
    equipment: list[str]
    is_active: bool
