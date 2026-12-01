import re
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, HttpUrl, field_validator, model_validator

from app.core.constants import RESERVED_ALIASES

ALIAS_PATTERN = re.compile(r"^[a-z0-9_-]{3,32}$")


def validate_custom_alias(value: str | None) -> str | None:
    """Validate and normalize a custom URL alias.

    Args:
        value (str | None): The short code alias.

    Returns:
        str | None: Return the short code lowered if was valid.
        Return None if value is None.

    Raises:
        ValueError: Raised when alias not match with regex or is reserved.
    """
    if value is None:
        return None

    alias = value.lower()

    if not ALIAS_PATTERN.fullmatch(alias):
        raise ValueError(
            "Alias must contain 3 to 32 characters and use only "
            "letters, numbers, hyphens or underscores."
        )

    if alias in RESERVED_ALIASES:
        raise ValueError("This alias is reserved.")
    return alias


def validate_future_expiration(value: datetime | None) -> datetime | None:
    """Ensure expiration dates are timezone-aware and in the future.

    Args:
        value (datetime | None): The expires_at field value.

    Returns:
        datetime | None: The value validated with timezone and in the future.
        If value is None, return None.

    Raises:
        ValueError: Raised when value has not timezone or is not in the future.
    """
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Expiration date must include a timezone.")
    if value <= datetime.now(UTC):
        raise ValueError("Expiration date must be in the future.")

    return value


class URLCreate(BaseModel):
    """Schema for creating a shortened URL."""

    original_url: HttpUrl
    expires_at: datetime | None = None
    custom_alias: str | None = None

    _validate_expires_at = field_validator("expires_at")(validate_future_expiration)

    _validate_custom_alias = field_validator("custom_alias")(validate_custom_alias)


class URLResponse(BaseModel):
    """Schema for returning a shortened URL."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    original_url: str
    short_code: str
    created_at: datetime
    expires_at: datetime | None
    is_active: bool


class URLUpdate(BaseModel):
    """Schema for updating an existing shortened URL."""

    original_url: HttpUrl | None = None
    expires_at: datetime | None = None
    is_active: bool | None = None

    _validate_expires_at = field_validator("expires_at")(validate_future_expiration)

    @model_validator(mode="after")
    def validate_update_fields(self) -> "URLUpdate":
        """Ensure at least one valid field was provided for updating."""
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")

        if "original_url" in self.model_fields_set and self.original_url is None:
            raise ValueError("original_url cannot be null.")

        if "is_active" in self.model_fields_set and self.is_active is None:
            raise ValueError("is_active cannot be null.")

        return self


class URLListResponse(BaseModel):
    """Schema for returning a paginated list of URLs."""

    urls: list[URLResponse]
    limit: int
    offset: int
