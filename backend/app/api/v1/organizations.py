from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession, OrgMembership
from app.models import Membership
from app.schemas.organization import OrganizationCreate, OrganizationWithRole
from app.services import organization as org_service

router = APIRouter(prefix="/organizations", tags=["organizations"])


def _with_role(membership: Membership) -> OrganizationWithRole:
    org = membership.organization
    return OrganizationWithRole(
        id=org.id, name=org.name, slug=org.slug, created_at=org.created_at, role=membership.role
    )


@router.post("", response_model=OrganizationWithRole, status_code=status.HTTP_201_CREATED)
def create_organization(
    body: OrganizationCreate, user: CurrentUser, db: DbSession
) -> OrganizationWithRole:
    org = org_service.create_organization(db, body.name, user)
    return _with_role(org.memberships[0])


@router.get("", response_model=list[OrganizationWithRole])
def list_organizations(user: CurrentUser, db: DbSession) -> list[OrganizationWithRole]:
    return [_with_role(m) for m in org_service.list_user_organizations(db, user.id)]


@router.get("/{organization_id}", response_model=OrganizationWithRole)
def get_organization(membership: OrgMembership) -> OrganizationWithRole:
    return _with_role(membership)
