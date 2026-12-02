from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.models.url import URL
from app.models.user import User
from app.repositories.url_repository import URLRepository
from app.services.url_service import URLService, URLShortCodeConflictError


def test_create_url_persists_url_in_database(
    db_session: Session,
    user: User,
) -> None:
    """Ensure URLService creates and persists a URL in PostgreSQL.

    Args:
    db_session (Session): Fixture instance for database.
    user (User): A user stored in test database.
    """
    repository = URLRepository(db_session)
    service = URLService(repository)

    created_url = service.create_url("https://example.com/articles/erty", user)

    persisted_url = db_session.get(URL, created_url.id)

    assert persisted_url is not None
    assert persisted_url.original_url == "https://example.com/articles/erty"
    assert persisted_url.short_code == created_url.short_code
    assert len(persisted_url.short_code) == URLService.CODE_LENGTH
    assert persisted_url.is_active is True
    assert persisted_url.created_at is not None


def test_get_original_url_retrieves_persisted_url(
    db_session: Session,
    url_factory: Callable[[User], URL],
    user: User,
) -> None:
    """Ensure URLService retrieves a URL persisted in PostgreSQL.

    Args:
    db_session (Session): Fixture instance for database.
    url_factory (Callable[[User], URL]): Factory that creates a URL instance for
    testing.
    user (User): A user stored in test database.
    """
    repository = URLRepository(db_session)
    service = URLService(repository)

    url = url_factory(user)
    db_session.add(url)
    db_session.flush()

    original_url = service.get_original_url(url.short_code)

    assert original_url == url.original_url


def test_create_url_with_custom_alias_in_database(
    db_session: Session,
    user: User,
) -> None:
    """Ensure a custom alias is persisted in PostgreSQL for premium users.

    Args:
    db_session (Session): Fixture instance for database.
    user (User): A user stored in test database.
    """
    user.plan = "premium"
    db_session.flush()

    repository = URLRepository(db_session)
    service = URLService(repository)

    created_url = service.create_url(
        "https://example.com/articles/erty",
        user,
        custom_alias="My-Alias",
    )

    persisted_url = db_session.get(URL, created_url.id)

    assert persisted_url is not None
    assert persisted_url.short_code == "my-alias"
    assert persisted_url.original_url == "https://example.com/articles/erty"


def test_create_url_raises_conflict_for_duplicate_custom_alias(
    db_session: Session,
    user: User,
) -> None:
    """Ensure PostgreSQL uniqueness violations are converted to conflicts.

    Args:
    db_session (Session): Fixture instance for database.
    user (User): A user stored in test database.
    """
    user.plan = "premium"
    db_session.flush()

    repository = URLRepository(db_session)
    service = URLService(repository)

    service.create_url(
        "https://example.com/first",
        user,
        custom_alias="my-alias",
    )

    with pytest.raises(URLShortCodeConflictError):
        service.create_url(
            "https://example.com/second",
            user,
            custom_alias="my-alias",
        )


def test_get_original_url_deactivates_expired_url_in_database(
    db_session: Session,
    url_factory: Callable[[User], URL],
    user: User,
) -> None:
    """Ensure expired URLs are automatically deactivated in PostgreSQL.

    Args:
        db_session (Session): Fixture instance for database.
        url_factory (Callable[[User], URL]): Factory that creates a URL instance for
        testing.
        user (User): A user stored in test database.
    """
    repository = URLRepository(db_session)
    service = URLService(repository)

    url = url_factory(user)
    url.expires_at = datetime.now(UTC) - timedelta(days=1)

    db_session.add(url)
    db_session.flush()

    original_url = service.get_original_url(url.short_code)

    db_session.refresh(url)

    assert original_url is None
    assert url.is_active is False
