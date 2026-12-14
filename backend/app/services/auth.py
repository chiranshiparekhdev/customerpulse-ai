from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import security
from app.core.exceptions import EmailAlreadyRegistered, InvalidCredentials
from app.models import Organization, User
from app.repositories import user as user_repo
from app.services import organization as org_service


def register_user(
    db: Session,
    *,
    name: str,
    email: str,
    password: str,
    organization_name: str | None,
) -> tuple[User, Organization]:
    """Create a user plus an initial organization with owner membership, atomically."""
    if user_repo.get_by_email(db, email) is not None:
        raise EmailAlreadyRegistered()

    user = User(name=name, email=email, password_hash=security.hash_password(password))
    db.add(user)
    org = org_service.add_organization(db, organization_name or f"{name}'s Organization", user)
    try:
        db.commit()
    except IntegrityError:
        # Lost a race with a concurrent registration of the same email.
        db.rollback()
        raise EmailAlreadyRegistered() from None
    return user, org


def authenticate(db: Session, *, email: str, password: str) -> tuple[str, int]:
    """Return (access token, lifetime seconds), or raise InvalidCredentials."""
    user = user_repo.get_by_email(db, email)
    if user is None:
        security.verify_dummy_password(password)
        raise InvalidCredentials()
    if not security.verify_password(password, user.password_hash) or not user.is_active:
        raise InvalidCredentials()
    return security.create_access_token(user.id)
