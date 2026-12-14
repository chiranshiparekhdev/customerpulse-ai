import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.customer import Customer
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, str_enum


class InteractionType(enum.StrEnum):
    CALL = "call"
    EMAIL = "email"
    MEETING = "meeting"
    SUPPORT = "support"


class Interaction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "interactions"
    __table_args__ = (
        CheckConstraint("length(trim(subject)) > 0", name="subject_not_blank"),
        # Composite FK: the customer must belong to the SAME organization as the
        # interaction. The database rejects cross-organization references outright.
        ForeignKeyConstraint(
            ["customer_id", "organization_id"],
            ["customers.id", "customers.organization_id"],
            ondelete="CASCADE",
            name="fk_interactions_customer_id_organization_id_customers",
        ),
        # Serves the per-customer timeline (filter by customer, order by time).
        Index("ix_interactions_customer_id_occurred_at", "customer_id", "occurred_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    # Kept (as NULL) if the author's account is deleted: history outlives the user.
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    type: Mapped[InteractionType] = mapped_column(str_enum(InteractionType, "type"), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    customer: Mapped[Customer] = relationship(back_populates="interactions")
