import uuid
from datetime import datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    StringConstraints,
    model_validator,
)

from app.models import CustomerStatus
from app.schemas.auth import NormalizedEmail
from app.schemas.common import OptionalPhone, OptionalWebsite, blank_to_none, optional_text

CustomerName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
# Blank becomes null; otherwise validated and lowercased.
OptionalEmail = Annotated[NormalizedEmail | None, BeforeValidator(blank_to_none)]


class CustomerBase(BaseModel):
    contact_name: optional_text(200) = None
    email: OptionalEmail = None
    phone: OptionalPhone = None
    website: OptionalWebsite = None
    industry: optional_text(100) = None


class CustomerCreate(CustomerBase):
    name: CustomerName
    status: CustomerStatus = CustomerStatus.LEAD


class CustomerUpdate(CustomerBase):
    """PATCH body: only fields that are sent are changed."""

    name: CustomerName | None = None
    status: CustomerStatus | None = None

    @model_validator(mode="after")
    def _required_fields_cannot_be_nulled(self) -> "CustomerUpdate":
        for field in ("name", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    contact_name: str | None
    email: EmailStr | None
    phone: str | None
    website: str | None
    industry: str | None
    status: CustomerStatus
    created_at: datetime
    updated_at: datetime
