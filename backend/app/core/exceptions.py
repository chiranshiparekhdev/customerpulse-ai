"""Domain errors raised by services; mapped to HTTP responses in app.main."""


class AppError(Exception):
    status_code = 400
    detail = "Bad request"

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.detail
        super().__init__(self.detail)


class EmailAlreadyRegistered(AppError):
    status_code = 409
    detail = "An account with this email already exists"


class InvalidCredentials(AppError):
    # Deliberately identical for unknown email, wrong password and inactive user.
    status_code = 401
    detail = "Incorrect email or password"


class NotAuthenticated(AppError):
    status_code = 401
    detail = "Could not validate credentials"


class OrganizationNotFound(AppError):
    # Also returned when the user is not a member: never confirm that an ID exists.
    status_code = 404
    detail = "Organization not found"


class CustomerNotFound(AppError):
    # Also returned when the customer belongs to an organization the user is not in.
    status_code = 404
    detail = "Customer not found"


class InteractionNotFound(AppError):
    status_code = 404
    detail = "Interaction not found"


class PermissionDenied(AppError):
    status_code = 403
    detail = "You do not have permission to perform this action"
