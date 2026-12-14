"""Reusable FastAPI dependencies: DB session, authentication, organization access."""

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import (
    CustomerNotFound,
    InteractionNotFound,
    NotAuthenticated,
    OrganizationNotFound,
)
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import Customer, Interaction, Membership, User
from app.repositories import customer as customer_repo
from app.repositories import interaction as interaction_repo
from app.repositories import organization as org_repo
from app.repositories import user as user_repo

# auto_error=False so a missing header goes through our own 401 (HTTPBearer's default is 403).
_bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise NotAuthenticated()
    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise NotAuthenticated()
    user = user_repo.get_by_id(db, user_id)
    # Re-check on every request so deactivated users lose access immediately.
    if user is None or not user.is_active:
        raise NotAuthenticated()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_org_membership(organization_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Membership:
    """Membership of the current user in the path's organization.

    Use this on every route that takes an organization_id. Non-members get the same
    404 as a nonexistent organization, so IDs cannot be probed (prevents IDOR).
    """
    membership = org_repo.get_membership(db, user.id, organization_id)
    if membership is None:
        raise OrganizationNotFound()
    return membership


OrgMembership = Annotated[Membership, Depends(get_org_membership)]


@dataclass
class CustomerAccess:
    customer: Customer
    membership: Membership


def get_customer_access(customer_id: uuid.UUID, user: CurrentUser, db: DbSession) -> CustomerAccess:
    """Load a customer by ID only if the current user belongs to its organization.

    The organization is derived from the record, never from client input. Records in
    other organizations produce the same 404 as records that do not exist.
    """
    found = customer_repo.get_with_membership(db, customer_id, user.id)
    if found is None:
        raise CustomerNotFound()
    return CustomerAccess(customer=found[0], membership=found[1])


CustomerAccessDep = Annotated[CustomerAccess, Depends(get_customer_access)]


@dataclass
class InteractionAccess:
    interaction: Interaction
    membership: Membership


def get_interaction_access(
    interaction_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> InteractionAccess:
    """Same guarantees as get_customer_access, for interactions."""
    found = interaction_repo.get_with_membership(db, interaction_id, user.id)
    if found is None:
        raise InteractionNotFound()
    return InteractionAccess(interaction=found[0], membership=found[1])


InteractionAccessDep = Annotated[InteractionAccess, Depends(get_interaction_access)]
