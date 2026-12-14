import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints, model_validator

from app.models import InteractionType
from app.schemas.common import optional_text

Subject = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class InteractionCreate(BaseModel):
    type: InteractionType
    subject: Subject
    notes: optional_text(20000) = None
    # Must carry a timezone; defaults to "now" when omitted.
    occurred_at: AwareDatetime | None = None


class InteractionUpdate(BaseModel):
    """PATCH body: only fields that are sent are changed. The customer cannot be changed."""

    type: InteractionType | None = None
    subject: Subject | None = None
    notes: optional_text(20000) = None
    occurred_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def _required_fields_cannot_be_nulled(self) -> "InteractionUpdate":
        for field in ("type", "subject", "occurred_at"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class InteractionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    customer_id: uuid.UUID
    created_by_id: uuid.UUID | None
    type: InteractionType
    subject: str
    notes: str | None
    occurred_at: datetime
    created_at: datetime
    updated_at: datetime
