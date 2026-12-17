from datetime import UTC, datetime, timedelta
from http import HTTPStatus

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.email_verification_token_service import (
    EmailVerificationTokenService,
)

LOGIN_URL = "/auth/login"
REGISTER_URL = "/auth/register"
VERIFY_EMAIL_URL = "/auth/verify-email"


def test_login_url_returns_200(
    client_with_db: TestClient, user: User, password: str
) -> None:
    """Tests if login route returns 200 status code if schema is correct.

    Args:
    client_with_db (TestClient): A test client connected to the test database.
    user (User): A user stored in test database.
    password (str): A plain password.
    """
    response = client_with_db.post(
        LOGIN_URL,
        data={
            "username": user.email,
            "password": password,
        },
    )

    assert response.status_code == HTTPStatus.OK

    data = response.json()

    assert data["access_token"]
    assert data["token_type"] == "bearer"


def test_login_with_incorrect_password_returns_401(
    client_with_db: TestClient,
    user: User,
) -> None:
    """Tests if login route returns 401 status code if password is incorrect.

    Args:
    client_with_db (TestClient): A test client connected to the test database.
    user (User): A user stored in test database.
    """
    response = client_with_db.post(
        LOGIN_URL,
        data={
            "username": user.email,
            "password": "wrongpassword",
        },
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {"detail": "User credentials invalid."}


def test_login_with_nonexistent_user_returns_401(
    client_with_db: TestClient, password: str
) -> None:
    """Tests if login route returns 401 status code if user do not exist.

    Args:
    client_with_db (TestClient): A test client connected to the test database.
    password (str): A plain password.
    """
    response = client_with_db.post(
        LOGIN_URL,
        data={
            "username": "invalid_email@email.com",
            "password": password,
        },
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {"detail": "User credentials invalid."}


def test_login_with_inactive_user_returns_401(
    client_with_db: TestClient, user: User, password: str
) -> None:
    """Tests if login route returns 401 status code if user is inactive.

    Args:
    client_with_db (TestClient): A test client connected to the test database.
    user (User): A user stored in test database.
    password (str): A plain password.
    """
    user.is_active = False
    response = client_with_db.post(
        LOGIN_URL,
        data={
            "username": user.email,
            "password": password,
        },
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_register_user_returns_201(client_with_db: TestClient) -> None:
    """Ensure user registration returns 201 and public user data.

    Args:
        client_with_db (TestClient): A test client connected to the test database.
    """
    response = client_with_db.post(
        REGISTER_URL,
        json={
            "email": "newuser@example.com",
            "password": "strongpassword",
            "preferred_language": "en",
        },
    )

    assert response.status_code == HTTPStatus.CREATED

    data = response.json()

    assert data["id"]
    assert data["email"] == "newuser@example.com"
    assert data["plan"] == "free"
    assert data["is_active"] is True
    assert "password" not in data
    assert "hashed_password" not in data


def test_register_user_with_existing_email_returns_409(
    client_with_db: TestClient,
    user: User,
) -> None:
    """Ensure registration rejects an email that already exists.

    Args:
        client_with_db (TestClient): A test client connected to the test database.
        user (User): A user stored in test database.
    """
    response = client_with_db.post(
        REGISTER_URL,
        json={
            "email": user.email,
            "password": "strongpassword",
        },
    )

    assert response.status_code == HTTPStatus.CONFLICT


def test_register_user_with_invalid_password_returns_422(
    client_with_db: TestClient,
) -> None:
    """Ensure registration rejects passwords shorter than the minimum.

    Args:
        client_with_db (TestClient): A test client connected to the test database.
    """
    response = client_with_db.post(
        REGISTER_URL,
        json={
            "email": "newuser@example.com",
            "password": "short",
        },
    )

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY


def test_verify_email_returns_200(
    client_with_db: TestClient,
    db_session: Session,
) -> None:
    """Ensure a valid verification token confirms the user's email.

    Args:
        client_with_db (TestClient): A test client connected to the test database.
        db_session (Session): The test database session.
    """
    token_service = EmailVerificationTokenService()
    token = token_service.generate_token()

    register_response = client_with_db.post(
        REGISTER_URL,
        json={
            "email": "verify@example.com",
            "password": "strongpassword",
        },
    )

    assert register_response.status_code == HTTPStatus.CREATED

    repository = UserRepository(db_session)
    user = repository.get_by_email("verify@example.com")

    assert user is not None

    user.email_verification_token_hash = token_service.hash_token(token)
    user.email_verification_expires_at = token_service.get_expiration()
    db_session.commit()

    response = client_with_db.post(
        VERIFY_EMAIL_URL,
        json={"token": token},
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"message": "Email successfully verified."}
    assert user.is_email_verified is True
    assert user.email_verification_token_hash is None
    assert user.email_verification_expires_at is None


def test_verify_email_with_invalid_token_returns_400(
    client_with_db: TestClient,
    db_session: Session,
) -> None:
    """Ensure an invalid verification token returns HTTP 400.

    Args:
        client_with_db (TestClient): A test client connected to the test database.
        db_session (Session): The test database session.
    """
    token_service = EmailVerificationTokenService()
    token = token_service.generate_token()

    register_response = client_with_db.post(
        REGISTER_URL,
        json={
            "email": "expired@example.com",
            "password": "strongpassword",
        },
    )

    assert register_response.status_code == HTTPStatus.CREATED

    user = UserRepository(db_session).get_by_email("expired@example.com")

    assert user is not None

    user.email_verification_token_hash = token_service.hash_token(token)
    user.email_verification_expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()

    response = client_with_db.post(
        VERIFY_EMAIL_URL,
        json={"token": token},
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_verify_email_with_expired_token_returns_400(
    client_with_db: TestClient,
    db_session: Session,
) -> None:
    """Ensure an expired verification token returns HTTP 400.

    Args:
        client_with_db (TestClient): A test client connected to the test database.
        db_session (Session): The test database session.
    """
    token_service = EmailVerificationTokenService()
    token = token_service.generate_token()

    register_response = client_with_db.post(
        REGISTER_URL,
        json={
            "email": "expired@example.com",
            "password": "strongpassword",
        },
    )

    assert register_response.status_code == HTTPStatus.CREATED

    user = UserRepository(db_session).get_by_email("expired@example.com")

    assert user is not None

    user.email_verification_token_hash = token_service.hash_token(token)
    user.email_verification_expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()

    response = client_with_db.post(
        VERIFY_EMAIL_URL,
        json={"token": token},
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_verify_email_without_token_returns_422(
    client_with_db: TestClient,
) -> None:
    """Ensure a missing verification token returns HTTP 422.

    Args:
        client_with_db (TestClient): A test client connected to the test database.
    """
    response = client_with_db.post(VERIFY_EMAIL_URL, json={})

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY


def test_login_with_unverified_email_returns_401(
    client_with_db: TestClient,
    user: User,
    password: str,
) -> None:
    """Ensure users with unverified emails cannot log in.

    Args:
        client_with_db (TestClient): A test client connected to the test database.
        user (User): A user stored in the test database.
        password (str): A plain password.
    """
    user.is_email_verified = False

    response = client_with_db.post(
        LOGIN_URL,
        data={
            "username": user.email,
            "password": password,
        },
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {"detail": "User credentials invalid."}
