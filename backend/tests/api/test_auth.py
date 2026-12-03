from http import HTTPStatus

from fastapi.testclient import TestClient

from app.models.user import User

LOGIN_URL = "/auth/login"
REGISTER_URL = "/auth/register"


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
