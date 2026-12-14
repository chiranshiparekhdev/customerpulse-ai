import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.schemas.organization import OrganizationResponse

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
# Upper bound limits Argon2 CPU/memory abuse from huge inputs.
Password = Annotated[str, Field(min_length=8, max_length=128)]
# Lowercased so "A@x.com" and "a@x.com" are the same account (DB also enforces it).
NormalizedEmail = Annotated[
    EmailStr, StringConstraints(to_lower=True, strip_whitespace=True, max_length=320)
]


class RegisterRequest(BaseModel):
    name: Name
    email: NormalizedEmail
    password: Password
    organization_name: Name | None = None


class LoginRequest(BaseModel):
    email: NormalizedEmail
    # No min_length here: don't reveal password rules to someone probing login.
    password: Annotated[str, Field(min_length=1, max_length=128)]


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: EmailStr
    is_active: bool
    created_at: datetime


class RegisterResponse(BaseModel):
    user: UserResponse
    organization: OrganizationResponse


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
