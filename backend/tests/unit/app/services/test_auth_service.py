from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

from app.core.enums import EmailLanguage
from app.core.security import decode_access_token, verify_password
from app.models.user import User
from app.repositories.user_repository import UserEmailConflictError
from app.services.auth_service import (
    AuthService,
    InvalidCredentialsError,
    InvalidEmailVerificationTokenError,
)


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


def test_register_stores_preferred_language(
    service: AuthService,
    repository: MagicMock,
    mock_user: User,
    password: str,
) -> None:
    """Tests if register method stores user preferred language.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
        mock_user (User): A mocked user. Used to get user email.
        password (str): A plain password.
    """
    repository.create_user.return_value = mock_user

    service.register(
        email=mock_user.email,
        password=password,
        preferred_language=EmailLanguage.PT_BR,
    )

    created_user = repository.create_user.call_args.args[0]

    assert created_user.preferred_language == EmailLanguage.PT_BR


def test_register_generates_and_stores_verification_token_hash(
    service: AuthService,
    repository: MagicMock,
    mock_user: User,
    password: str,
) -> None:
    """Tests if register method generates and stores verification token hash.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
        mock_user (User): A mocked user. Used to get user email.
        password (str): A plain password.
    """
    repository.create_user.return_value = mock_user

    service.register(email=mock_user.email, password=password)

    created_user = repository.create_user.call_args.args[0]

    assert created_user.email_verification_token_hash is not None
    assert len(created_user.email_verification_token_hash) == 64


def test_register_sets_verification_expiration(
    service: AuthService,
    repository: MagicMock,
    mock_user: User,
    password: str,
) -> None:
    """Tests if register method sets verification expiration date and time.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
        mock_user (User): A mocked user. Used to get user email.
        password (str): A plain password.
    """
    repository.create_user.return_value = mock_user

    before_registration = datetime.now(UTC)

    service.register(email=mock_user.email, password=password)

    after_registration = datetime.now(UTC)

    created_user = repository.create_user.call_args.args[0]
    expires_at = created_user.email_verification_expires_at

    assert expires_at is not None
    assert before_registration + timedelta(minutes=30) <= expires_at
    assert expires_at <= after_registration + timedelta(minutes=30)


def test_register_sends_verification_email(
    service: AuthService,
    repository: MagicMock,
    email_service: MagicMock,
    mock_user: User,
    password: str,
) -> None:
    """Tests if register method sends a verification email.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
        email_service (MagicMock): A mocked EmailService instance.
        mock_user (User): A mocked user. Used to get user email.
        password (str): A plain password.
    """
    repository.create_user.return_value = mock_user

    service.register(email=mock_user.email, password=password)

    email_service.send_email.assert_called_once()

    call_kwargs = email_service.send_email.call_args.kwargs

    assert call_kwargs["to"] == mock_user.email
    assert call_kwargs["subject"] == "Verify your email address - ERTY"
    assert call_kwargs["html"]
    assert call_kwargs["text"]


def test_register_sends_email_in_preferred_language(
    service: AuthService,
    repository: MagicMock,
    email_service: MagicMock,
    mock_user: User,
    password: str,
) -> None:
    """Tests if register method sends email in user preferred language.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
        email_service (MagicMock): A mocked EmailService instance.
        mock_user (User): A mocked user. Used to get user email.
        password (str): A plain password.
    """
    repository.create_user.return_value = mock_user

    service.register(
        email=mock_user.email,
        password=password,
        preferred_language=EmailLanguage.PT_BR,
    )

    call_kwargs = email_service.send_email.call_args.kwargs

    assert call_kwargs["subject"] == "Confirme seu endereço de e-mail - ERTY"
    assert "Bem-vindo ao ERTY!" in call_kwargs["html"]
    assert "Bem-vindo ao ERTY!" in call_kwargs["text"]


def test_verify_email_success(
    service: AuthService,
    repository: MagicMock,
    mock_user: User,
) -> None:
    """Ensure a valid token verifies the user's email and is invalidated.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
        mock_user (User): A mocked user. Used to get user email.
    """
    token = service.token_service.generate_token()

    mock_user.is_email_verified = False
    mock_user.email_verification_token_hash = service.token_service.hash_token(token)
    mock_user.email_verification_expires_at = service.token_service.get_expiration()
    repository.get_by_verification_token_hash.return_value = mock_user

    service.verify_email(token)

    assert mock_user.is_email_verified is True
    assert mock_user.email_verification_token_hash is None
    assert mock_user.email_verification_expires_at is None

    repository.get_by_verification_token_hash.assert_called_once_with(
        service.token_service.hash_token(token)
    )


def test_verify_email_raises_error_when_token_does_not_exist(
    service: AuthService,
    repository: MagicMock,
) -> None:
    """Ensure an unknown token raises an error.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
    """
    repository.get_by_verification_token_hash.return_value = None

    with pytest.raises(InvalidEmailVerificationTokenError):
        service.verify_email("invalid-token")


def test_verify_email_raises_error_when_token_is_expired(
    service: AuthService,
    repository: MagicMock,
    mock_user: User,
) -> None:
    """Ensure an expired token cannot verify the user's email.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
        mock_user (User): A mocked user. Used to get user email.
    """
    token = service.token_service.generate_token()

    mock_user.is_email_verified = False
    mock_user.email_verification_token_hash = service.token_service.hash_token(token)
    mock_user.email_verification_expires_at = datetime.now(UTC) - timedelta(minutes=1)
    repository.get_by_verification_token_hash.return_value = mock_user

    with pytest.raises(InvalidEmailVerificationTokenError):
        service.verify_email(token)

    assert mock_user.is_email_verified is False


def test_verify_email_raises_error_when_email_is_already_verified(
    service: AuthService,
    repository: MagicMock,
    mock_user: User,
) -> None:
    """Ensure an already verified email cannot be verified again.

    Args:
        service (AuthService): A AuthService with a mocked repository.
        repository (MagicMock): A mocked UserRepository instance.
        mock_user (User): A mocked user. Used to get user email.
    """
    token = service.token_service.generate_token()

    mock_user.is_email_verified = True
    mock_user.email_verification_token_hash = service.token_service.hash_token(token)
    mock_user.email_verification_expires_at = service.token_service.get_expiration()
    repository.get_by_verification_token_hash.return_value = mock_user

    with pytest.raises(InvalidEmailVerificationTokenError):
        service.verify_email(token)


def test_authenticate_raises_error_when_email_is_not_verified(
    authenticated_service: AuthService,
    mock_user: User,
    password: str,
) -> None:
    """Ensure users with unverified emails cannot authenticate.

    Args:
        authenticated_service (AuthService): An AuthService with a mocked user.
        mock_user (User): A mocked user.
        password (str): A plain password.
    """
    mock_user.is_email_verified = False

    with pytest.raises(
        InvalidCredentialsError,
        match="User credentials invalid.",
    ):
        authenticated_service.authenticate(
            email=mock_user.email,
            password=password,
        )
