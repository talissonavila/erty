from unittest.mock import MagicMock, patch

import pytest

from app.core.security import decode_access_token, verify_password
from app.models.user import User
from app.repositories.user_repository import UserEmailConflictError
from app.services.auth_service import AuthService, InvalidCredentialsError


def test_authenticate_raises_error_when_user_not_found(
    service: AuthService, repository: MagicMock, mock_user: User, password: str
):
    """Tests if authenticate method raises InvalidCredentialsError with proper message
    when user is not found.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
        mock_user (User): A mocked user. Used to get user email.
        password (str): A plain password.
    """
    repository.get_by_email.return_value = None
    with pytest.raises(InvalidCredentialsError, match="User credentials invalid."):
        service.authenticate(email=mock_user.email, password=password)

    repository.get_by_email.assert_called_once_with(mock_user.email)


def test_authenticate_raises_error_when_user_is_inactive(
    authenticated_service: AuthService, mock_user: User, password: str
):
    """Tests if authenticate method raises InvalidCredentialsError with proper message
    when user is inactive.

    Args:
        authenticated_service (AuthService): A mocked AuthService with a mocked user
        created.
        mock_user (User): A mocked user.
        password (str): A plain password.
    """
    mock_user.is_active = False
    with pytest.raises(InvalidCredentialsError, match="User credentials invalid."):
        authenticated_service.authenticate(
            email=mock_user.email,
            password=password,
        )


@patch("app.services.auth_service.verify_password", return_value=False)
def test_authenticate_raises_error_when_password_is_incorrect(
    mock_verify_password,
    authenticated_service: AuthService,
    mock_user: User,
    password: str,
):
    """Tests if authenticate method raises InvalidCredentialsError with proper message
    when password is incorrect.

    Args:
        mock_verify_password ():
        authenticated_service (AuthService): A mocked AuthService with a mocked user
        created.
        mock_user (User): A mocked user.
        password (str):
    """
    with pytest.raises(InvalidCredentialsError, match="User credentials invalid."):
        authenticated_service.authenticate(email=mock_user.email, password=password)
    mock_verify_password.assert_called_once_with(
        plain_password=password,
        hashed_password=mock_user.hashed_password,
    )


def test_authenticate_returns_token_when_credentials_are_valid(
    authenticated_service: AuthService,
    mock_user: User,
    password: str,
):
    """Tests if authenticate method returns a JWT token when credentials are valid.

    Args:
        authenticated_service (AuthService): A mocked AuthService with a mocked user
        created.
        mock_user (User): A mocked user.
        password (str): A plain password.
    """
    access_token = authenticated_service.authenticate(
        email=mock_user.email,
        password=password,
    )
    assert isinstance(access_token, str)
    assert access_token != ""


def test_authenticate_returns_token_with_user_id_as_subject(
    authenticated_service: AuthService,
    mock_user: User,
    password: str,
):
    """Tests if authenticate method returns token with user id as payload subject.

    Args:
        authenticated_service (AuthService): A mocked AuthService with a mocked user
        created.
        mock_user (User): A mocked user.
        password (str): A plain password.
    """
    access_token = authenticated_service.authenticate(
        email=mock_user.email,
        password=password,
    )

    payload = decode_access_token(access_token)

    assert payload is not None

    assert all(key in payload for key in ["sub", "iat", "exp"])
    assert payload["sub"] == str(mock_user.id)

    issued_at = payload["iat"]
    expires_at = payload["exp"]

    assert isinstance(issued_at, (int, float))
    assert isinstance(expires_at, (int, float))

    assert expires_at > issued_at


def test_register_creates_user(
    service: AuthService,
    repository: MagicMock,
    mock_user: User,
    password: str,
):
    """Ensure register creates a user with the provided email.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
        mock_user (User): A mocked user.
        password (str): A plain password.
    """
    repository.create_user.return_value = mock_user

    user = service.register(email=mock_user.email, password=password)

    assert user == mock_user
    repository.create_user.assert_called_once()


def test_register_hashes_password(
    service: AuthService,
    repository: MagicMock,
    mock_user: User,
    password: str,
):
    """Ensure register stores a hashed password instead of plain text.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
        mock_user (User): A mocked user.
        password (str): A plain password.
    """
    repository.create_user.return_value = mock_user

    service.register(email=mock_user.email, password=password)

    created_user = repository.create_user.call_args.args[0]

    assert created_user.hashed_password != password
    assert verify_password(password, created_user.hashed_password)


def test_register_raises_error_when_email_already_exists(
    service: AuthService,
    repository: MagicMock,
    password: str,
):
    """Ensure register propagates email conflict errors.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
        password (str): A plain password.
    """
    repository.create_user.side_effect = UserEmailConflictError(
        "This user email already exists."
    )

    with pytest.raises(
        UserEmailConflictError,
        match="This user email already exists.",
    ):
        service.register(email="existing@example.com", password=password)
