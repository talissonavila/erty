import secrets
import string
from datetime import UTC, datetime
from typing import TypedDict

from app.core.constants import (
    DEFAULT_URL_LIMIT_VALUE,
    DEFAULT_URL_OFFSET_VALUE,
    FREE_ACTIVE_URL_LIMIT,
    FREE_TOTAL_URL_LIMIT,
)
from app.models.url import URL
from app.models.user import User
from app.repositories.url_repository import URLRepository, URLShortCodeConflictError


class URLLimitExceededError(Exception):
    """Raised when a user exceeds the URL limits of their plan."""


class CustomAliasNotAllowedError(Exception):
    """Raised when a user without premium plan tries to use a custom alias."""


class URLCodeGenerationError(Exception):
    """Raised when a unique short code cannot be generated."""


class URLNotFoundError(Exception):
    """Raised when a URL does not exist or does not belong to the user."""

    def __init__(self, message: str = "URL not found.") -> None:
        """Initialize the exception with an error message.
        Args:
            message (str): Description of the URL error.
            Defaltus to "URL not found."
        """
        self.message = message
        super().__init__(message)


class URLUpdateData(TypedDict, total=False):
    """Fields that can be updated on a URL."""

    original_url: str
    expires_at: datetime | None
    is_active: bool


class URLService:
    """Handle business logic for shortened URLs."""

    CODE_LENGTH = 8
    MAX_ATTEMPTS = 5
    CODE_CHARACTERS = string.ascii_lowercase + string.digits

    def __init__(self, repository: URLRepository) -> None:
        """Initialize the service with a URL repository.

        Args:
            repository (URLRepository): Handle database operations for shortened URLs.
        """
        self.repository = repository

    def _generate_short_code(self) -> str:
        """Returns a cryptographically secure random short code."""
        return "".join(
            secrets.choice(self.CODE_CHARACTERS) for _ in range(self.CODE_LENGTH)
        )

    def create_url(
        self,
        original_url: str,
        user: User,
        expires_at: datetime | None = None,
        custom_alias: str | None = None,
    ) -> URL:
        """Create and persist a shortened URL.

        Args:
            original_url (str): Original URL to be shortened.
            user (User): User that is creating the shortened URL.
            expires_at (datetime | None = None): Optional expiration date.
            custom_alias (str | None): A optional custom alias available only for
            premium users. Defaults to None.

        Returns:
            The persisted URL model.

        Raises:
            CustomAliasNotAllowedError: Raised when custom alias is not None and
            user is not premium.
            URLCodeGenerationError: Raised when can't generate short code.
            URLShortCodeConflictError: If a short code violates its unique constraints.
        """
        if custom_alias is not None and user.plan != "premium":
            raise CustomAliasNotAllowedError(
                "Custom aliases are only available for premium users."
            )

        self._validate_creation_limits(user)

        if custom_alias is not None:
            short_code = custom_alias.lower()

            if self.repository.get_by_short_code(short_code) is not None:
                raise URLShortCodeConflictError("The short code already exists.")
            url = URL(
                original_url=original_url,
                short_code=short_code,
                user_id=user.id,
                expires_at=expires_at,
            )
            return self.repository.create(url)

        for _ in range(self.MAX_ATTEMPTS):
            short_code = self._generate_short_code()

            if self.repository.get_by_short_code(short_code) is not None:
                continue

            url = URL(
                original_url=original_url,
                short_code=short_code,
                user_id=user.id,
                expires_at=expires_at,
            )
            try:
                return self.repository.create(url)
            except URLShortCodeConflictError:
                continue
        raise URLCodeGenerationError("Unable to generate a unique short code.")

    def get_original_url(self, short_code: str) -> str | None:
        """Retrieve the original URL if the shortened URL is valid.

        Args:
            short_code (str): Short code used to identify the URL.

        Returns:
            str | None: Original URL if it exists, is active and has not expired.
            None, otherwise.
        """
        short_code = short_code.lower()
        url = self.repository.get_by_short_code(short_code)

        if url is None or not url.is_active:
            return None

        if url.expires_at is not None and url.expires_at <= datetime.now(UTC):
            url.is_active = False
            self.repository.update(url)
            return None

        return url.original_url

    def list_urls(
        self,
        user_id: int,
        limit: int = DEFAULT_URL_LIMIT_VALUE,
        offset: int = DEFAULT_URL_OFFSET_VALUE,
    ) -> list[URL]:
        """List URLs belonging to a user.

        Args:
            user_id (int): ID of the authenticated user.
            limit (int): Maximum number of URLs to retrieve. Defaults to 20.
            offset (int): Number of URLs to skip. Defaults to 0.

        Returns:
            list[URL]: List of URLs belonging to the specified user.
        """
        return self.repository.get_all_by_user_id(
            user_id=user_id,
            limit=limit,
            offset=offset,
        )

    def get_url(
        self,
        url_id: int,
        user_id: int,
    ) -> URL:
        """Retrieve a URL only if it belongs to the specified user.

        Args:
            url_id (int): ID of the URL.
            user_id (int): ID of the authenticated user.

        Returns:
            URL: The requested URL.

        Raises:
            URLNotFoundError: Raised when the URL does not exist or belongs to another
            user.
        """
        url = self.repository.get_by_id_and_user_id(
            url_id=url_id,
            user_id=user_id,
        )
        if url is None:
            raise URLNotFoundError()
        return url

    def update_url(
        self,
        url_id: int,
        user_id: int,
        updates: URLUpdateData,
    ) -> URL:
        """Update a URL belonging to the specified user.

        Args:
            url_id (int): ID of the URL.
            user_id (int): ID of the authenticated user.
            updates (URLUpdateData): Fields to update.

        Returns:
            URL: Updated URL.

        Raises:
            URLNotFoundError: Raised when the URL does not exist or belongs to another
            user.
        """
        url = self.get_url(url_id=url_id, user_id=user_id)

        if user_id and updates and url.user.plan != "premium":
            now = datetime.now(UTC)

            will_be_active = updates.get("is_active", url.is_active)
            will_expire_at = updates.get("expires_at", url.expires_at)

            will_count_as_active = will_be_active and (
                will_expire_at is None or will_expire_at > now
            )

            currently_counts_as_active = url.is_active and (
                url.expires_at is None or url.expires_at > now
            )

            if will_count_as_active and not currently_counts_as_active:
                active_urls = self.repository.count_active_by_user_id(user_id)

                if active_urls >= FREE_ACTIVE_URL_LIMIT:
                    raise URLLimitExceededError(
                        "Free users can have up to 20 active URLs."
                    )

        for field, value in updates.items():
            setattr(url, field, value)

        return self.repository.update(url)

    def delete_url(self, url_id: int, user_id: int) -> None:
        """Delete a URL belonging to the specified user.

        Args:
            url_id (int): ID of the URL.
            user_id (int): ID of the authenticated user.

        Raises:
            URLNotFoundError: Raised when the URL does not exist or belongs to another
            user.
        """
        url = self.get_url(url_id=url_id, user_id=user_id)
        self.repository.delete(url=url)

    def _validate_creation_limits(self, user: User) -> None:
        """Validate URL creation limits according to the user's plan.

        Args:
            user (User): The current user.
        """
        if user.plan == "premium":
            return

        total_urls = self.repository.count_total_by_user_id(user.id)

        if total_urls >= FREE_TOTAL_URL_LIMIT:
            raise URLLimitExceededError("Free users can create up to 30 URLs.")

        active_urls = self.repository.count_active_by_user_id(user.id)

        if active_urls >= FREE_ACTIVE_URL_LIMIT:
            raise URLLimitExceededError("Free users can have up to 20 active URLs.")
