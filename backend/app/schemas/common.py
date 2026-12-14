import re
from typing import Annotated, Any
from urllib.parse import urlparse

from pydantic import AfterValidator, BaseModel, BeforeValidator, StringConstraints


class Page[T](BaseModel):
    """Standard envelope for paginated lists."""

    items: list[T]
    total: int
    limit: int
    offset: int


def blank_to_none(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip() or None
    return value


def optional_text(max_length: int) -> Any:
    """Optional string: trimmed, blank becomes null, length-limited."""
    return Annotated[
        Annotated[str, StringConstraints(max_length=max_length)] | None,
        BeforeValidator(blank_to_none),
    ]


def _check_phone(value: str | None) -> str | None:
    if value is not None and not re.fullmatch(r"\+?[0-9 ()\-.]{5,30}", value):
        raise ValueError("Phone may contain digits, spaces and + ( ) - . only (5-30 chars)")
    return value


def _check_website(value: str | None) -> str | None:
    if value is None:
        return value
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Website must be a full http(s) URL")
    return value


OptionalPhone = Annotated[optional_text(50), AfterValidator(_check_phone)]
OptionalWebsite = Annotated[optional_text(2048), AfterValidator(_check_website)]
