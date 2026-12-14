import uuid
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Interaction, Membership


def get_with_membership(
    db: Session, interaction_id: uuid.UUID, user_id: uuid.UUID
) -> tuple[Interaction, Membership] | None:
    """Fetch an interaction ONLY if `user_id` is a member of its organization."""
    row = db.execute(
        select(Interaction, Membership)
        .join(
            Membership,
            (Membership.organization_id == Interaction.organization_id)
            & (Membership.user_id == user_id),
        )
        .where(Interaction.id == interaction_id)
    ).first()
    return (row[0], row[1]) if row else None


def list_for_customer(
    db: Session,
    *,
    organization_id: uuid.UUID,
    customer_id: uuid.UUID,
    order: Literal["asc", "desc"],
    limit: int,
    offset: int,
) -> tuple[list[Interaction], int]:
    # Filter by organization as well as customer (defence in depth).
    query = select(Interaction).where(
        Interaction.organization_id == organization_id, Interaction.customer_id == customer_id
    )
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    if order == "asc":
        ordering = (Interaction.occurred_at.asc(), Interaction.id.asc())
    else:
        ordering = (Interaction.occurred_at.desc(), Interaction.id.desc())
    items = db.scalars(query.order_by(*ordering).limit(limit).offset(offset))
    return list(items), total
