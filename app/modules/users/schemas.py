from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

from app.core.roles import Role


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UserRegister(InputModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=255)]

    @field_validator("email")
    @classmethod
    def normalized_email(cls, value: str) -> str:
        return value.strip().lower()


class UserLogin(InputModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalized_email(cls, value: str) -> str:
        return value.strip().lower()


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: str
    full_name: str
    role: Role


class TokenResponse(BaseModel):
    token: str
    token_type: str = "bearer"


class UsersLookup(InputModel):
    user_ids: list[UUID] = Field(max_length=10000)
