"""Import every model here so it is registered on Base.metadata (used by Alembic)."""

from app.models.customer import Customer, CustomerStatus
from app.models.interaction import Interaction, InteractionType
from app.models.membership import Membership, Role
from app.models.organization import Organization
from app.models.user import User

__all__ = [
    "Customer",
    "CustomerStatus",
    "Interaction",
    "InteractionType",
    "Membership",
    "Organization",
    "Role",
    "User",
]
