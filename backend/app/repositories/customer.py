import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Customer, CustomerStatus, Membership


def get_with_membership(
    db: Session, customer_id: uuid.UUID, user_id: uuid.UUID
) -> tuple[Customer, Membership] | None:
    """Fetch a customer ONLY if `user_id` is a member of its organization.

    One query joins the record to the caller's membership, so a customer in someone
    else's organization is indistinguishable from one that does not exist.
    """
    row = db.execute(
        select(Customer, Membership)
        .join(
            Membership,
            (Membership.organization_id == Customer.organization_id)
            & (Membership.user_id == user_id),
        )
        .where(Customer.id == customer_id)
    ).first()
    return (row[0], row[1]) if row else None


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_for_organization(
    db: Session,
    organization_id: uuid.UUID,
    *,
    search: str | None,
    status: CustomerStatus | None,
    limit: int,
    offset: int,
) -> tuple[list[Customer], int]:
    query = select(Customer).where(Customer.organization_id == organization_id)
    if status is not None:
        query = query.where(Customer.status == status)
    if search:
        pattern = f"%{_escape_like(search)}%"
        query = query.where(
            Customer.name.ilike(pattern, escape="\\")
            | Customer.contact_name.ilike(pattern, escape="\\")
        )
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    # id is the tie-breaker so pages never overlap or skip rows.
    items = db.scalars(
        query.order_by(Customer.created_at.desc(), Customer.id.desc()).limit(limit).offset(offset)
    )
    return list(items), total
