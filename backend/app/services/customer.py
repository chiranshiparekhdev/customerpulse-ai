from sqlalchemy.orm import Session

from app.models import Customer, CustomerStatus, Membership
from app.repositories import customer as customer_repo
from app.schemas.customer import CustomerCreate, CustomerUpdate
from app.services.permissions import require_manager


def create_customer(db: Session, membership: Membership, data: CustomerCreate) -> Customer:
    require_manager(membership)
    customer = Customer(organization_id=membership.organization_id, **data.model_dump())
    db.add(customer)
    db.commit()
    return customer


def list_customers(
    db: Session,
    membership: Membership,
    *,
    search: str | None,
    status: CustomerStatus | None,
    limit: int,
    offset: int,
) -> tuple[list[Customer], int]:
    return customer_repo.list_for_organization(
        db,
        membership.organization_id,
        search=search.strip() if search else None,
        status=status,
        limit=limit,
        offset=offset,
    )


def update_customer(
    db: Session, membership: Membership, customer: Customer, data: CustomerUpdate
) -> Customer:
    require_manager(membership)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(customer, field, value)
    db.commit()
    return customer


def delete_customer(db: Session, membership: Membership, customer: Customer) -> None:
    """Also removes the customer's interactions (ON DELETE CASCADE)."""
    require_manager(membership)
    db.delete(customer)
    db.commit()
