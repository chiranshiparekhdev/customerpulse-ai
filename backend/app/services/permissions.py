"""Role rules in one place, so routes and services never re-implement them.

- Owner/admin: manage customers; edit or delete any interaction in the organization.
- Member: read customers; create interactions; edit or delete only their own.
"""

from app.core.exceptions import PermissionDenied
from app.models import Interaction, Membership, Role

_MANAGER_ROLES = {Role.OWNER, Role.ADMIN}


def is_manager(membership: Membership) -> bool:
    return membership.role in _MANAGER_ROLES


def require_manager(membership: Membership) -> None:
    if not is_manager(membership):
        raise PermissionDenied()


def require_can_modify_interaction(membership: Membership, interaction: Interaction) -> None:
    """Managers, or the member who created the interaction. Caller has already verified
    that membership.organization_id matches the interaction's organization."""
    if is_manager(membership):
        return
    if interaction.created_by_id is not None and interaction.created_by_id == membership.user_id:
        return
    raise PermissionDenied()
