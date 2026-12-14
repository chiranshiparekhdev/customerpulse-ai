"""Database-level constraints, relationships and deletion behaviour."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Membership, Organization, Role, User


def make_user(db: Session, email: str = "u@example.com") -> User:
    user = User(name="U", email=email, password_hash="x")
    db.add(user)
    db.flush()
    return user


def make_org(db: Session, slug: str = "org-1") -> Organization:
    org = Organization(name="Org", slug=slug)
    db.add(org)
    db.flush()
    return org


def test_uuid_primary_keys_and_timezone_aware_timestamps(db: Session) -> None:
    user = make_user(db)
    db.refresh(user)
    assert isinstance(user.id, uuid.UUID)
    assert user.created_at.tzinfo is not None
    assert user.updated_at.tzinfo is not None
    assert user.is_active is True


def test_updated_at_changes_on_update(db: Session) -> None:
    org = make_org(db)
    db.refresh(org)
    before = org.updated_at
    # now() is fixed per transaction, so move the stored value back to prove onupdate fires.
    db.execute(
        text("UPDATE organizations SET updated_at = :t WHERE id = :i"),
        {"t": before - timedelta(days=1), "i": org.id},
    )
    db.refresh(org)
    org.name = "Renamed"
    db.flush()
    db.refresh(org)
    assert org.updated_at >= before


def test_duplicate_email_rejected(db: Session) -> None:
    make_user(db, "dup@example.com")
    with pytest.raises(IntegrityError):
        make_user(db, "dup@example.com")


def test_uppercase_email_rejected_by_check_constraint(db: Session) -> None:
    with pytest.raises(IntegrityError):
        make_user(db, "Mixed@Example.com")


def test_duplicate_slug_rejected(db: Session) -> None:
    make_org(db, "same")
    with pytest.raises(IntegrityError):
        make_org(db, "same")


def test_duplicate_membership_rejected(db: Session) -> None:
    user, org = make_user(db), make_org(db)
    db.add(Membership(user_id=user.id, organization_id=org.id, role=Role.OWNER))
    db.flush()
    db.add(Membership(user_id=user.id, organization_id=org.id, role=Role.MEMBER))
    with pytest.raises(IntegrityError):
        db.flush()


def test_membership_requires_existing_user_and_org(db: Session) -> None:
    db.add(Membership(user_id=uuid.uuid4(), organization_id=uuid.uuid4(), role=Role.MEMBER))
    with pytest.raises(IntegrityError):
        db.flush()


def test_invalid_role_rejected_by_database(db: Session) -> None:
    user, org = make_user(db), make_org(db)
    with pytest.raises(IntegrityError):
        db.execute(
            text(
                "INSERT INTO memberships (id, organization_id, user_id, role) "
                "VALUES (:id, :o, :u, 'superuser')"
            ),
            {"id": uuid.uuid4(), "o": org.id, "u": user.id},
        )


def test_role_defaults_to_member(db: Session) -> None:
    user, org = make_user(db), make_org(db)
    m = Membership(user_id=user.id, organization_id=org.id)
    db.add(m)
    db.flush()
    assert m.role == Role.MEMBER


def test_many_to_many_through_membership(db: Session) -> None:
    alice, bob = make_user(db, "a@example.com"), make_user(db, "b@example.com")
    org1, org2 = make_org(db, "o1"), make_org(db, "o2")
    for user, org, role in [
        (alice, org1, Role.OWNER),
        (alice, org2, Role.MEMBER),
        (bob, org1, Role.ADMIN),
    ]:
        db.add(Membership(user_id=user.id, organization_id=org.id, role=role))
    db.flush()
    db.refresh(alice)
    db.refresh(org1)
    assert {m.organization_id for m in alice.memberships} == {org1.id, org2.id}
    assert {m.user_id for m in org1.memberships} == {alice.id, bob.id}


def test_deleting_organization_cascades_to_memberships_but_keeps_users(db: Session) -> None:
    user, org = make_user(db), make_org(db)
    db.add(Membership(user_id=user.id, organization_id=org.id, role=Role.OWNER))
    db.flush()
    db.expire_all()
    db.delete(db.get(Organization, org.id))
    db.flush()
    assert db.scalar(select(func.count()).select_from(Membership)) == 0
    assert db.get(User, user.id) is not None


def test_deleting_user_cascades_to_memberships_but_keeps_organizations(db: Session) -> None:
    user, org = make_user(db), make_org(db)
    db.add(Membership(user_id=user.id, organization_id=org.id, role=Role.OWNER))
    db.flush()
    db.expire_all()
    db.delete(db.get(User, user.id))
    db.flush()
    assert db.scalar(select(func.count()).select_from(Membership)) == 0
    assert db.get(Organization, org.id) is not None
