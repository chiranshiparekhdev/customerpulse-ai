from datetime import UTC, datetime
from typing import Literal

from sqlalchemy.orm import Session

from app.models import Customer, Interaction, Membership
from app.repositories import interaction as interaction_repo
from app.schemas.interaction import InteractionCreate, InteractionUpdate
from app.services.permissions import require_can_modify_interaction


def create_interaction(
    db: Session, membership: Membership, customer: Customer, data: InteractionCreate
) -> Interaction:
    """Any organization member may log an interaction. `customer` was loaded through the
    caller's own membership, and the DB's composite FK enforces the same-organization rule."""
    interaction = Interaction(
        organization_id=customer.organization_id,
        customer_id=customer.id,
        created_by_id=membership.user_id,
        type=data.type,
        subject=data.subject,
        notes=data.notes,
        occurred_at=data.occurred_at or datetime.now(UTC),
    )
    db.add(interaction)
    db.commit()
    return interaction


def list_interactions(
    db: Session,
    customer: Customer,
    *,
    order: Literal["asc", "desc"],
    limit: int,
    offset: int,
) -> tuple[list[Interaction], int]:
    return interaction_repo.list_for_customer(
        db,
        organization_id=customer.organization_id,
        customer_id=customer.id,
        order=order,
        limit=limit,
        offset=offset,
    )


def update_interaction(
    db: Session, membership: Membership, interaction: Interaction, data: InteractionUpdate
) -> Interaction:
    require_can_modify_interaction(membership, interaction)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(interaction, field, value)
    db.commit()
    return interaction


def delete_interaction(db: Session, membership: Membership, interaction: Interaction) -> None:
    require_can_modify_interaction(membership, interaction)
    db.delete(interaction)
    db.commit()
