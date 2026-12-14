import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Membership, Organization


def get_membership(
    db: Session, user_id: uuid.UUID, organization_id: uuid.UUID
) -> Membership | None:
    """The single source of truth for "may this user touch this organization"."""
    return db.scalar(
        select(Membership).where(
            Membership.user_id == user_id, Membership.organization_id == organization_id
        )
    )


def list_memberships_for_user(db: Session, user_id: uuid.UUID) -> list[Membership]:
    return list(
        db.scalars(
            select(Membership)
            .join(Organization)
            .where(Membership.user_id == user_id)
            .order_by(Organization.created_at, Organization.id)
        )
    )
