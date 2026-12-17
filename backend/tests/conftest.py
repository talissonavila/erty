import string
from collections.abc import Callable, Generator
from typing import cast
from unittest.mock import MagicMock, create_autospec

import pytest
from faker import Faker
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.routes.auth import get_auth_service
from app.core.security import create_access_token, get_password_hash
from app.db.session import SessionLocal, engine, get_db
from app.main import app
from app.models.url import URL
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.email_service import EmailService
from app.services.email_verification_token_service import EmailVerificationTokenService


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Provide a test client for the FastAPI application."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Provide an isolated database session for integration tests."""
    connection = engine.connect()
    transaction = connection.begin()

    session = SessionLocal(
        bind=connection,
        join_transaction_mode="create_savepoint",
    )

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def db_dependency() -> Generator[Session, None, None]:
    """Provide a session through the get_db dependency."""
    yield from get_db()


@pytest.fixture
def url_factory() -> Callable[[User], URL]:
    """Provide a factory for generating fake URL instances.

    Returns:
        Callable[[User], URL]: Fake instance of URL.
    """
    fake = Faker()

    def build_url(user: User) -> URL:
        return URL(
            user_id=user.id,
            original_url=fake.url(),
            short_code=fake.unique.lexify(
                text="????????",
                letters=string.ascii_lowercase,
            ),
        )

    return build_url


@pytest.fixture
def client_with_db(
    client: TestClient,
    db_session: Session,
    email_service: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> TestClient:
    """Provide a test client connected to the test database.

    The authentication service uses the real repository and test database,
    while email delivery is mocked to prevent external API requests.

    Args:
        client (TestClient): The test client.
        db_session (Session): Fixture instance for database.
        email_service (MagicMock): A mocked EmailService instance.
        monkeypatch (pytest.MonkeyPatch): Used to replace short code generation method.

    Returns:
        client (TestClient): The test client configured with the database override.
    """

    def override_get_db() -> Generator[Session, None, None]:
        """Yield the test database session."""
        yield db_session

    def override_get_auth_service() -> AuthService:
        """Provide an authentication service with mocked email delivery."""
        return AuthService(
            repository=UserRepository(db_session),
            email_service=cast(EmailService, email_service),
            token_service=EmailVerificationTokenService(),
        )

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(
        app.dependency_overrides,
        get_auth_service,
        override_get_auth_service,
    )

    return client


@pytest.fixture
def password() -> str:
    """Returns a plain password."""
    return "mysecretpassword"


@pytest.fixture
def user(db_session: Session, password: str) -> User:
    """Returns a user.

    Args:
        db_session (Session): Fixture instance for database.
        password (str): A plain password.
    """
    user = User(
        email="user_erty@email.com",
        hashed_password=get_password_hash(password),
        is_active=True,
        is_email_verified=True,
    )

    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    return user


@pytest.fixture
def another_user(db_session: Session, password: str) -> User:
    """Returns another user.

    Args:
        db_session (Session): Fixture instance for database.
        password (str): A plain password.
    """
    user = User(
        email="user2_erty@email.com",
        hashed_password=get_password_hash(password),
        is_active=True,
        is_email_verified=True,
    )

    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    return user


@pytest.fixture
def repository() -> MagicMock:
    """Returns a mocked UserRepository instance."""
    return cast(
        MagicMock,
        create_autospec(
            UserRepository,
            instance=True,
            spec_set=True,
        ),
    )


@pytest.fixture
def email_service() -> MagicMock:
    """Returns a mocked EmailService instance."""
    return cast(
        MagicMock,
        create_autospec(
            EmailService,
            instance=True,
            spec_set=True,
        ),
    )


@pytest.fixture
def service(
    repository: MagicMock,
    email_service: MagicMock,
) -> AuthService:
    """Returns a AuthService with a mocked repository.

    Args:
        repository (MagicMock): The mocked UserRepository instance.
        email_service (MagicMock): The mocked EmailService instance.
    """
    return AuthService(
        repository=cast(UserRepository, repository),
        email_service=cast(EmailService, email_service),
        token_service=EmailVerificationTokenService(),
    )


@pytest.fixture
def mock_user(password: str) -> User:
    """Returns a mocked User.

    Args:
        password (str): A plain password fixture.
    """
    return User(
        id=1,
        email="user_by_id@example.com",
        hashed_password=get_password_hash(password),
        is_active=True,
        is_email_verified=True,
    )


@pytest.fixture
def authenticated_service(
    service: AuthService,
    repository: MagicMock,
    mock_user: User,
) -> AuthService:
    """Returns an AuthService configured with a valid user.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
        mock_user (User): A mocked user.
    """
    repository.get_by_email.return_value = mock_user
    return service


@pytest.fixture
def plain_password() -> str:
    """Provide a plain password for testing.

    Returns:
        str: A plain password to use in tests.
    """
    return "mysecretpassword"


@pytest.fixture
def access_token(user: User) -> str:
    """Returns a valid access token for an existing user."

    Args:
        user (User):  A user stored in test database.
    """
    return create_access_token(subject=str(user.id))
