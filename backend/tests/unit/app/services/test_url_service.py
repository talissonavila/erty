from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock, create_autospec

import pytest

from app.models.url import URL
from app.models.user import User
from app.repositories.url_repository import URLRepository, URLShortCodeConflictError
from app.services.url_service import (
    CustomAliasNotAllowedError,
    URLCodeGenerationError,
    URLLimitExceededError,
    URLNotFoundError,
    URLService,
    URLUpdateData,
)
from backend.app.core.constants import FREE_ACTIVE_URL_LIMIT, FREE_TOTAL_URL_LIMIT

ORIGINAL_URL = "https://www.python.org/"
SHORT_CODE = "abc12345"
NEW_SHORT_CODE = "def67890"


@pytest.fixture
def repository() -> MagicMock:
    """Returns a mocked URLRepository instance."""
    repository = cast(
        MagicMock,
        create_autospec(
            URLRepository,
            instance=True,
            spec_set=True,
        ),
    )
    repository.count_total_by_user_id.return_value = 0
    repository.count_active_by_user_id.return_value = 0
    return repository


@pytest.fixture
def service(repository: MagicMock) -> URLService:
    """Returns a URLService with a mocked repository.

    Args:
        repository (MagicMock): The mocked URLRepository instance.
    """
    return URLService(repository=cast(URLRepository, repository))


@pytest.fixture
def url_factory() -> Callable[..., URL]:
    """Returns URL instances with customizable attributes."""

    def factory(
        original_url: str = ORIGINAL_URL,
        short_code: str = SHORT_CODE,
        is_active: bool = True,
        expires_at: datetime | None = None,
    ) -> URL:
        """Returns a valid URL.

        Args:
            original_url (str): A valid URL address. Defaults to ORIGINAL_URL const.
            short_code (str): A valid short code. Defaults to SHORT_CODE const.
            is_active (bool): A flag if shortened URL is valid or not. Defaults to True.
            expires_at (datetime | None): A date and time value to expires the
            shortened URL. Defaults to None.
        """
        return URL(
            original_url=original_url,
            short_code=short_code,
            is_active=is_active,
            expires_at=expires_at,
        )

    return factory


@pytest.fixture
def url(url_factory: Callable[..., URL]) -> URL:
    """Returns a default active URL without expiration.

    Args:
       url_factory (Callable[..., URL]): Factory used to create URL instances.
    """
    return url_factory()


@pytest.fixture
def expired_url(url_factory: Callable[..., URL]) -> URL:
    """Returns an expired URL.

    Args:
       url_factory (Callable[..., URL]): Factory used to create URL instances.
    """
    return url_factory(
        expires_at=datetime.now(UTC) - timedelta(days=1),
    )


@pytest.fixture
def future_expiration_url(url_factory: Callable[..., URL]) -> URL:
    """Returns a URL with a future expiration date.

    Args:
       url_factory (Callable[..., URL]): Factory used to create URL instances.
    """
    return url_factory(
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )


@pytest.fixture
def short_code_generator(
    monkeypatch: pytest.MonkeyPatch,
    service: URLService,
) -> Callable[[list[str]], None]:
    """Allows tests to control generated short codes.

    Args:
        monkeypatch (pytest.MonkeyPatch): Pytest fixture used to replace the short
        code generator.
        service (URLService): The URLService instance whose code generator is replaced.

    Returns:
        configure (Callable[[list[str]], None]):  Function that configures the short
        codes to be generated.
    """

    def configure(codes: list[str]) -> None:
        """Function that configures the short codes to be generated.

        Args:
            codes (list[str]): Short codes to be returned by the generator.
        """
        generated_codes = iter(codes)

        monkeypatch.setattr(
            service,
            "_generate_short_code",
            lambda: next(generated_codes),
        )

    return configure


def test_generate_short_code_returns_valid_code(service: URLService) -> None:
    """Tests whether a valid short code is generated.

    Args:
        service (URLService): The URLService instance.
    """
    short_code = service._generate_short_code()

    assert len(short_code) == URLService.CODE_LENGTH
    assert all(char in URLService.CODE_CHARACTERS for char in short_code)


def test_create_url_persists_url(
    service: URLService,
    repository: MagicMock,
    short_code_generator: Callable[[list[str]], None],
    user: User,
) -> None:
    """Tests whether a unique short code is generated and the URL is persisted.

    Args:
        service (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        short_code_generator (Callable[[list[str]], None]): Function used to configure
        the generated short codes.
        user (User): A user stored in test database.
    """
    short_code_generator([SHORT_CODE])
    repository.get_by_short_code.return_value = None

    expected_url = URL(
        original_url="https://example.com",
        short_code=SHORT_CODE,
        user_id=user.id,
    )
    repository.create.return_value = expected_url

    result = service.create_url("https://example.com", user)

    assert result is expected_url
    repository.get_by_short_code.assert_called_once_with(SHORT_CODE)
    repository.create.assert_called_once()

    persisted_url = cast(URL, repository.create.call_args.args[0])

    assert persisted_url.original_url == "https://example.com"
    assert persisted_url.short_code == SHORT_CODE


def test_create_url_retries_when_code_already_exists(
    service: URLService,
    repository: MagicMock,
    url_factory: Callable[..., URL],
    short_code_generator: Callable[[list[str]], None],
    user: User,
) -> None:
    """Tests whether a new short code is generated when a collision occurs.

    Args:
        service (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        url_factory (Callable[..., URL]): Factory used to create URL instances.
        short_code_generator (Callable[[list[str]], None]): Function used to configure
        the generated short codes.
        user (User): A user stored in test database.
    """
    existing_url = url_factory(short_code="taken123")

    repository.get_by_short_code.side_effect = [existing_url, None]
    short_code_generator(["taken123", NEW_SHORT_CODE])

    expected_url = url_factory(
        original_url="https://example.com",
        short_code=NEW_SHORT_CODE,
    )
    repository.create.return_value = expected_url

    result = service.create_url("https://example.com", user)

    assert result is expected_url
    assert repository.get_by_short_code.call_count == 2
    repository.create.assert_called_once()

    persisted_url = cast(URL, repository.create.call_args.args[0])

    assert persisted_url.short_code == NEW_SHORT_CODE


def test_create_url_raises_error_after_max_attempts(
    service: URLService,
    repository: MagicMock,
    url_factory: Callable[..., URL],
    short_code_generator: Callable[[list[str]], None],
    user: User,
) -> None:
    """Tests whether an error is raised after all generation attempts fail.

    Args:
        service (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        url_factory (Callable[..., URL]): Factory used to create URL instances.
        short_code_generator (Callable[[list[str]], None]): Function used to configure
        the generated short codes.
        user (User): A user stored in test database.
    """
    existing_url = url_factory(short_code="taken123")

    repository.get_by_short_code.return_value = existing_url
    short_code_generator(["taken123"] * URLService.MAX_ATTEMPTS)

    with pytest.raises(URLCodeGenerationError):
        service.create_url("https://example.com", user)

    assert repository.get_by_short_code.call_count == URLService.MAX_ATTEMPTS
    repository.create.assert_not_called()


def test_create_url_retries_after_concurrent_collision(
    service: URLService,
    repository: MagicMock,
    short_code_generator: Callable[[list[str]], None],
    user: User,
) -> None:
    """Should retry when another request inserts the same code.

    Args:
        service (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        short_code_generator (Callable[[list[str]], None]): Function used to configure
        the generated short codes.
        user (User): A user stored in test database.
    """
    short_code_generator([SHORT_CODE, NEW_SHORT_CODE])
    repository.get_by_short_code.return_value = None

    expected_url = URL(
        original_url="https://example.com",
        short_code=NEW_SHORT_CODE,
        user_id=user.id,
    )

    repository.create.side_effect = [
        URLShortCodeConflictError("The short code already exists."),
        expected_url,
    ]

    result = service.create_url("https://example.com", user)

    assert result is expected_url
    assert repository.get_by_short_code.call_count == 2
    assert repository.create.call_count == 2


def test_get_original_url_returns_url_when_active_and_not_expired(
    repository: MagicMock,
    service: URLService,
    url: URL,
) -> None:
    """Returns the original URL when it is active and has no expiration date.

    Args:
        repository (MagicMock): The mocked URLRepository instance.
        service (URLService): The URLService instance.
        url (URL): The active URL instance without an expiration date.
    """
    repository.get_by_short_code.return_value = url

    result = service.get_original_url(SHORT_CODE)

    assert result == ORIGINAL_URL
    repository.get_by_short_code.assert_called_once_with(SHORT_CODE)


def test_get_original_url_returns_none_when_url_does_not_exist(
    service: URLService,
    repository: MagicMock,
) -> None:
    """Returns None when no URL matches the provided short code.

    Args:
        service (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
    """
    repository.get_by_short_code.return_value = None

    result = service.get_original_url("missing123")

    assert result is None
    repository.get_by_short_code.assert_called_once_with("missing123")


def test_get_original_url_returns_none_when_url_is_inactive(
    repository: MagicMock,
    service: URLService,
    url_factory: Callable[..., URL],
) -> None:
    """Returns None when the URL exists but is inactive.

    Args:
        repository (MagicMock): The mocked URLRepository instance.
        service (URLService): The URLService instance.
        url_factory (Callable[..., URL]): Factory used to create URL instances.
    """
    inactive_url = url_factory(is_active=False)
    repository.get_by_short_code.return_value = inactive_url

    result = service.get_original_url(SHORT_CODE)

    assert result is None
    repository.get_by_short_code.assert_called_once_with(SHORT_CODE)


def test_get_original_url_returns_none_when_url_is_expired(
    repository: MagicMock,
    service: URLService,
    expired_url: URL,
) -> None:
    """Returns None when the URL has already expired.

    Args:
        repository (MagicMock): The mocked URLRepository instance.
        service (URLService): The URLService instance.
        expired_url (URL): Fixture that returns an expired URL.
    """
    repository.get_by_short_code.return_value = expired_url

    result = service.get_original_url(SHORT_CODE)

    assert result is None
    repository.get_by_short_code.assert_called_once_with(SHORT_CODE)


def test_get_original_url_returns_url_when_expiration_is_in_future(
    repository: MagicMock, service: URLService, future_expiration_url: URL
) -> None:
    """Returns the original URL when its expiration date is in the future.

    Args:
        repository (MagicMock): The mocked URLRepository instance.
        serivce (URLService): The URLService instance.
        future_expiration_url (URL): Fixture that returns a URL with a future
        expiration date.
    """
    repository.get_by_short_code.return_value = future_expiration_url

    result = service.get_original_url(SHORT_CODE)

    assert result == ORIGINAL_URL
    repository.get_by_short_code.assert_called_once_with(SHORT_CODE)


def test_list_urls(
    service: URLService,
    repository: MagicMock,
    user: User,
    url: URL,
) -> None:
    """Tests if list_urls list only the URLs that belongs to the authenticated user.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        user (User): A user stored in test database.
        url (URL): The active URL instance without an expiration date.
    """
    repository.get_all_by_user_id.return_value = [url]

    result = service.list_urls(user_id=user.id)

    assert result == [url]
    repository.get_all_by_user_id.assert_called_once_with(
        user_id=user.id,
        limit=20,
        offset=0,
    )


def test_list_urls_with_pagination(
    service: URLService,
    repository: MagicMock,
    user: User,
    url: URL,
) -> None:
    """Tests if list_urls method passes pagination params to the repository.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        user (User): A user stored in test database.
        url (URL): The active URL instance without an expiration date.
    """
    repository.get_all_by_user_id.return_value = [url]

    result = service.list_urls(
        user_id=user.id,
        limit=10,
        offset=20,
    )

    assert result == [url]
    repository.get_all_by_user_id.assert_called_once_with(
        user_id=user.id, limit=10, offset=20
    )


def test_get_url(
    service: URLService,
    repository: MagicMock,
    user: User,
    url: URL,
) -> None:
    """Tests if get_url method returns a URL that belongs to the authenticated user.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        user (User): A user stored in test database.
        url (URL): The active URL instance without an expiration date.
    """
    repository.get_by_id_and_user_id.return_value = url

    result = service.get_url(url_id=1, user_id=user.id)

    assert result is url
    repository.get_by_id_and_user_id.assert_called_once_with(
        url_id=1,
        user_id=user.id,
    )


def test_get_url_raises_error_when_url_does_not_exist(
    service: URLService,
    repository: MagicMock,
    user: User,
) -> None:
    """Tests if get_url raises URLNotFoundError when the URL does not exist.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        user (User): A user stored in test database.
    """
    repository.get_by_id_and_user_id.return_value = None

    with pytest.raises(URLNotFoundError):
        service.get_url(url_id=999, user_id=user.id)


def test_get_url_raises_error_for_another_user(
    service: URLService,
    repository: MagicMock,
    user: User,
) -> None:
    """Tests if get_url raises URLNotFoundError when the URL belongs to another user.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        user (User): A user stored in test database.
    """
    repository.get_by_id_and_user_id.return_value = None

    with pytest.raises(URLNotFoundError):
        service.get_url(url_id=1, user_id=user.id)

    repository.get_by_id_and_user_id.assert_called_once_with(url_id=1, user_id=user.id)


def test_update_url(
    service: URLService,
    repository: MagicMock,
    user: User,
    url: URL,
) -> None:
    """Tests if update_url method updates a URL that belongs to the authenticated user.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        user (User): A user stored in test database.
        url (URL): The active URL instance without an expiration date.
    """
    repository.get_by_id_and_user_id.return_value = url
    repository.update.return_value = url
    url.user = user

    updates: URLUpdateData = {
        "original_url": "https://example.com",
        "is_active": False,
    }

    result = service.update_url(
        url_id=1,
        user_id=user.id,
        updates=updates,
    )

    assert result is url
    assert url.original_url == "https://example.com"
    assert url.is_active is False
    repository.update.assert_called_once_with(url)


def test_update_url_can_remove_expiration(
    service: URLService,
    repository: MagicMock,
    user: User,
    url_factory: Callable[..., URL],
) -> None:
    """Tests if update_url method allows removing an existing expiration date.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        user (User): A user stored in test database.
        url_factory (Callable[..., URL]): Factory used to create URL instances.
    """
    existing_expiration = datetime.now(UTC) + timedelta(days=1)
    url = url_factory(expires_at=existing_expiration)
    url.user = user

    repository.get_by_id_and_user_id.return_value = url
    repository.update.return_value = url

    result = service.update_url(
        url_id=1,
        user_id=user.id,
        updates={"expires_at": None},
    )

    assert result.expires_at is None
    repository.update.assert_called_once_with(url)


def test_update_url_raises_error_for_another_user(
    service: URLService,
    repository: MagicMock,
    user: User,
) -> None:
    """Tests if update_url raises URLNotFoundError when a user try to update a URL
    that belongs to another one.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        user (User): A user stored in test database.
    """
    repository.get_by_id_and_user_id.return_value = None

    with pytest.raises(URLNotFoundError):
        service.update_url(
            url_id=1,
            user_id=user.id,
            updates={"is_active": False},
        )

    repository.update.assert_not_called()


def test_delete_url(
    service: URLService,
    repository: MagicMock,
    user: User,
    url: URL,
) -> None:
    """Tests if delete_url deletes a URL that belongs to the authenticated user.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        user (User): A user stored in test database.
        url (URL): The active URL instance without an expiration date.
    """
    repository.get_by_id_and_user_id.return_value = url

    service.delete_url(url_id=1, user_id=user.id)

    repository.get_by_id_and_user_id.assert_called_once_with(
        url_id=1,
        user_id=user.id,
    )
    repository.delete.assert_called_once_with(url)


def test_delete_url_raises_error_for_another_user(
    service: URLService,
    repository: MagicMock,
    user: User,
) -> None:
    """Tests if delete_url raises URLNotFoundError when a user try to delete a URL
    that belongs to another one.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        user (User): A user stored in test database.
    """
    repository.get_by_id_and_user_id.return_value = None

    with pytest.raises(URLNotFoundError):
        service.delete_url(url_id=1, user_id=user.id)

    repository.delete.assert_not_called()


def test_get_original_url_normalizes_short_code_to_lowercase(
    service: URLService,
    repository: MagicMock,
) -> None:
    """Normalize uppercase short codes before querying the repository.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
    """
    repository.get_by_short_code.return_value = URL(
        original_url="https://example.com",
        short_code="market",
        user_id=1,
        is_active=True,
    )

    result = service.get_original_url("MARKET")

    assert result == "https://example.com"
    repository.get_by_short_code.assert_called_once_with("market")


def test_create_url_raises_conflict_for_existing_custom_alias(
    service: URLService,
    repository: MagicMock,
    user: User,
) -> None:
    """Raise a conflict when the custom alias already exists.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        user (User): A user stored in test database.
    """
    user.plan = "premium"

    existing_url = URL(
        original_url="https://another.com",
        short_code="my-alias",
        user_id=user.id,
    )
    repository.get_by_short_code.return_value = existing_url

    with pytest.raises(URLShortCodeConflictError):
        service.create_url(
            "https://example.com",
            user,
            custom_alias="my-alias",
        )

    repository.create.assert_not_called()


def test_create_url_with_custom_alias_for_premium_users(
    service: URLService,
    repository: MagicMock,
    user: User,
) -> None:
    """Allow premium users to create URL with custom aliases.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        user (User): A user stored in test database.
    """
    user.plan = "premium"
    repository.get_by_short_code.return_value = None

    expected_url = URL(
        original_url=ORIGINAL_URL,
        short_code="my-alias",
        user_id=user.id,
    )
    repository.create.return_value = expected_url

    result = service.create_url(
        original_url=ORIGINAL_URL,
        user=user,
        custom_alias="My-alias",
    )

    assert result is expected_url
    repository.get_by_short_code.assert_called_once_with("my-alias")
    repository.create.assert_called_once()

    persisted_url = cast(URL, repository.create.call_args.args[0])
    assert persisted_url.short_code == "my-alias"


def test_create_url_rejects_custom_alias_for_free_user(
    service: URLService,
    repository: MagicMock,
    user: User,
) -> None:
    """Reject custom aliases for free users.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        user (User): A user stored in test database.
    """
    user.plan = "free"

    with pytest.raises(CustomAliasNotAllowedError):
        service.create_url(
            "https://example.com",
            user,
            custom_alias="my-alias",
        )

    repository.get_by_short_code.assert_not_called()
    repository.create.assert_not_called()


def test_update_url_raises_error_when_active_limit_is_reached(
    service: URLService,
    repository: MagicMock,
    user: User,
    url_factory: Callable[..., URL],
) -> None:
    """Tests whether URL reactivation is blocked when the active limit is reached.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepositor instance.
        user (User): A user stored in test database.
        url_factory (Callable[..., URL]): Factory used to create URL instances.
    """
    user.plan = "free"
    url = url_factory(is_active=False)
    url.user = user

    repository.get_by_id_and_user_id.return_value = url
    repository.count_active_by_user_id.return_value = FREE_ACTIVE_URL_LIMIT

    with pytest.raises(URLLimitExceededError):
        service.update_url(
            url_id=1,
            user_id=user.id,
            updates={"is_active": True},
        )

    repository.update.assert_not_called()


def test_create_url_raises_error_when_total_limit_is_reached(
    service: URLService,
    repository: MagicMock,
    user: User,
) -> None:
    """Tests whether URL creation is blocked when the total limit is reached.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepositor instance.
        user (User): A user stored in test database.
    """
    user.plan = "free"
    repository.count_total_by_user_id.return_value = FREE_TOTAL_URL_LIMIT

    with pytest.raises(URLLimitExceededError):
        service.create_url("https://example.com", user)

    repository.count_active_by_user_id.assert_not_called()
    repository.create.assert_not_called()


def test_create_url_raises_error_when_active_limit_is_reached(
    service: URLService,
    repository: MagicMock,
    user: User,
) -> None:
    """Tests whether URL creation is blocked when the active limit is reached.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepositor instance.
        user (User): A user stored in test database.
    """
    user.plan = "free"
    repository.count_total_by_user_id.return_value = 10
    repository.count_active_by_user_id.return_value = FREE_ACTIVE_URL_LIMIT

    with pytest.raises(URLLimitExceededError):
        service.create_url("https://example.com", user)

    repository.create.assert_not_called()


def test_get_original_url_deactivates_expired_url(
    service: URLService,
    repository: MagicMock,
    url_factory: Callable[..., URL],
) -> None:
    """Tests whether expired URLs are automatically deactivated.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        url_factory (Callable[..., URL]): Factory used to create URL instances.
    """
    expired_url = url_factory(
        short_code="expired123",
        is_active=True,
        expires_at=datetime.now(UTC) - timedelta(days=1),
    )
    repository.get_by_short_code.return_value = expired_url

    result = service.get_original_url("expired123")

    assert result is None
    assert expired_url.is_active is False
    repository.update.assert_called_once_with(expired_url)


def test_get_original_url_returns_original_url_when_valid(
    service: URLService,
    repository: MagicMock,
    url_factory: Callable[..., URL],
) -> None:
    """Tests whether a valid URL returns its original URL.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        url_factory (Callable[..., URL]): Factory used to create URL instances.
    """
    valid_url = url_factory(
        short_code="valid123",
        is_active=True,
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )
    repository.get_by_short_code.return_value = valid_url

    result = service.get_original_url("valid123")

    assert result == valid_url.original_url
    repository.update.assert_not_called()


def test_get_original_url_returns_none_when_inactive(
    service: URLService,
    repository: MagicMock,
    url_factory: Callable[..., URL],
) -> None:
    """Tests whether an inactive URL returns None.

    Args:
        serivce (URLService): The URLService instance.
        repository (MagicMock): The mocked URLRepository instance.
        url_factory (Callable[..., URL]): Factory used to create URL instances.
    """
    inactive_url = url_factory(
        short_code="inactive123",
        is_active=False,
    )
    repository.get_by_short_code.return_value = inactive_url

    result = service.get_original_url("inactive123")

    assert result is None
    repository.update.assert_not_called()
