import re
import secrets
import uuid

from sqlalchemy.orm import Session

from app.models import Membership, Organization, Role, User
from app.repositories import organization as org_repo


def _make_slug(name: str) -> str:
    """URL-safe slug with a random suffix so uniqueness never needs a retry loop."""
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60].strip("-") or "org"
    return f"{base}-{secrets.token_hex(3)}"


def add_organization(db: Session, name: str, owner: User) -> Organization:
    """Stage an organization and its owner membership. Caller controls commit."""
    org = Organization(name=name, slug=_make_slug(name))
    org.memberships.append(Membership(user=owner, role=Role.OWNER))
    db.add(org)
    return org


def create_organization(db: Session, name: str, owner: User) -> Organization:
    org = add_organization(db, name, owner)
    db.commit()
    return org


def list_user_organizations(db: Session, user_id: uuid.UUID) -> list[Membership]:
    return org_repo.list_memberships_for_user(db, user_id)
