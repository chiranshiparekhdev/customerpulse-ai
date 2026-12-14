from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status

from app.api.deps import CustomerAccessDep, DbSession, OrgMembership
from app.models import CustomerStatus
from app.schemas.common import Page
from app.schemas.customer import CustomerCreate, CustomerResponse, CustomerUpdate
from app.schemas.interaction import InteractionCreate, InteractionResponse
from app.services import customer as customer_service
from app.services import interaction as interaction_service

router = APIRouter(prefix="/customers", tags=["customers"])

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


# `OrgMembership` reads `organization_id` from the query string and verifies that the
# caller is a member; a non-member gets 404. Record-level routes below derive the
# organization from the record instead.
@router.post("", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_customer(body: CustomerCreate, membership: OrgMembership, db: DbSession):
    return customer_service.create_customer(db, membership, body)


@router.get("", response_model=Page[CustomerResponse])
def list_customers(
    membership: OrgMembership,
    db: DbSession,
    search: Annotated[str | None, Query(max_length=100)] = None,
    status: CustomerStatus | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
):
    items, total = customer_service.list_customers(
        db, membership, search=search, status=status, limit=limit, offset=offset
    )
    return Page[CustomerResponse](items=items, total=total, limit=limit, offset=offset)


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(access: CustomerAccessDep):
    return access.customer


@router.patch("/{customer_id}", response_model=CustomerResponse)
def update_customer(body: CustomerUpdate, access: CustomerAccessDep, db: DbSession):
    return customer_service.update_customer(db, access.membership, access.customer, body)


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_customer(access: CustomerAccessDep, db: DbSession) -> Response:
    customer_service.delete_customer(db, access.membership, access.customer)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{customer_id}/interactions",
    response_model=InteractionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["interactions"],
)
def create_interaction(body: InteractionCreate, access: CustomerAccessDep, db: DbSession):
    return interaction_service.create_interaction(db, access.membership, access.customer, body)


@router.get(
    "/{customer_id}/interactions",
    response_model=Page[InteractionResponse],
    tags=["interactions"],
)
def list_interactions(
    access: CustomerAccessDep,
    db: DbSession,
    order: Literal["asc", "desc"] = "desc",
    limit: Limit = 20,
    offset: Offset = 0,
):
    items, total = interaction_service.list_interactions(
        db, access.customer, order=order, limit=limit, offset=offset
    )
    return Page[InteractionResponse](items=items, total=total, limit=limit, offset=offset)
