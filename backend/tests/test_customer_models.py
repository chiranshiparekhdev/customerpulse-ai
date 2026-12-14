"""Database-level guarantees for customers and interactions, independent of the API."""

import uuid

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Customer, Interaction, InteractionType, Organization, User


def make_org(db: Session, slug: str) -> Organization:
    org = Organization(name=slug, slug=slug)
    db.add(org)
    db.flush()
    return org


def make_customer(db: Session, org: Organization, name: str = "Acme") -> Customer:
    customer = Customer(organization_id=org.id, name=name)
    db.add(customer)
    db.flush()
    return customer


def make_interaction(db: Session, customer: Customer, **kw) -> Interaction:
    interaction = Interaction(
        organization_id=kw.pop("organization_id", customer.organization_id),
        customer_id=customer.id,
        type=kw.pop("type", InteractionType.CALL),
        subject=kw.pop("subject", "Hello"),
        **kw,
    )
    db.add(interaction)
    db.flush()
    return interaction


def test_customer_defaults(db: Session) -> None:
    customer = make_customer(db, make_org(db, "o1"))
    db.refresh(customer)
    assert isinstance(customer.id, uuid.UUID)
    assert customer.status.value == "lead"
    assert customer.created_at.tzinfo is not None and customer.updated_at.tzinfo is not None


def test_customer_requires_existing_organization(db: Session) -> None:
    db.add(Customer(organization_id=uuid.uuid4(), name="Orphan"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_customer_blank_name_and_invalid_status_rejected(db: Session) -> None:
    org = make_org(db, "o1")
    with pytest.raises(IntegrityError):
        make_customer(db, org, name="   ")
    db.rollback()
    org = make_org(db, "o2")
    with pytest.raises(IntegrityError):
        db.execute(
            text(
                "INSERT INTO customers (id, organization_id, name, status) "
                "VALUES (:id, :o, 'X', 'vip')"
            ),
            {"id": uuid.uuid4(), "o": org.id},
        )


def test_interaction_defaults_and_nullable_author(db: Session) -> None:
    interaction = make_interaction(db, make_customer(db, make_org(db, "o1")))
    db.refresh(interaction)
    assert interaction.created_by_id is None
    assert interaction.notes is None
    assert interaction.occurred_at.tzinfo is not None  # server default now()


def test_interaction_cannot_reference_customer_from_another_organization(db: Session) -> None:
    org_a, org_b = make_org(db, "a"), make_org(db, "b")
    customer_a = make_customer(db, org_a)
    with pytest.raises(IntegrityError):
        make_interaction(db, customer_a, organization_id=org_b.id)


def test_interaction_requires_existing_customer(db: Session) -> None:
    org = make_org(db, "o1")
    db.add(
        Interaction(
            organization_id=org.id,
            customer_id=uuid.uuid4(),
            type=InteractionType.CALL,
            subject="Ghost",
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()


def test_interaction_blank_subject_and_invalid_type_rejected(db: Session) -> None:
    customer = make_customer(db, make_org(db, "o1"))
    with pytest.raises(IntegrityError):
        make_interaction(db, customer, subject="  ")
    db.rollback()
    customer = make_customer(db, make_org(db, "o2"))
    with pytest.raises(IntegrityError):
        db.execute(
            text(
                "INSERT INTO interactions (id, organization_id, customer_id, type, subject) "
                "VALUES (:id, :o, :c, 'telepathy', 'S')"
            ),
            {"id": uuid.uuid4(), "o": customer.organization_id, "c": customer.id},
        )


def test_deleting_customer_cascades_to_interactions(db: Session) -> None:
    customer = make_customer(db, make_org(db, "o1"))
    make_interaction(db, customer)
    db.expire_all()
    db.delete(db.get(Customer, customer.id))
    db.flush()
    assert db.scalar(select(func.count()).select_from(Interaction)) == 0


def test_deleting_organization_cascades_to_customers_and_interactions(db: Session) -> None:
    org = make_org(db, "o1")
    make_interaction(db, make_customer(db, org))
    db.expire_all()
    db.delete(db.get(Organization, org.id))
    db.flush()
    assert db.scalar(select(func.count()).select_from(Customer)) == 0
    assert db.scalar(select(func.count()).select_from(Interaction)) == 0


def test_deleting_author_keeps_interaction_with_null_author(db: Session) -> None:
    user = User(name="U", email="u@example.com", password_hash="x")
    db.add(user)
    db.flush()
    interaction = make_interaction(db, make_customer(db, make_org(db, "o1")), created_by_id=user.id)
    interaction_id = interaction.id
    db.expire_all()
    db.delete(db.get(User, user.id))
    db.flush()
    db.expire_all()
    survivor = db.get(Interaction, interaction_id)
    assert survivor is not None and survivor.created_by_id is None
