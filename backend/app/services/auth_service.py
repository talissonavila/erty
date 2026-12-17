from datetime import UTC, datetime

from app.core.enums import EmailLanguage
from app.core.security import create_access_token, get_password_hash, verify_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.email_service import EmailService
from app.services.email_templates.verification import get_verification_email
from app.services.email_verification_token_service import (
    EmailVerificationTokenService,
)


class InvalidCredentialsError(Exception):
    """Raised when user credentials are invalid.

    Attributes:
        message (str): Description of the authentication error.
    """

    def __init__(
        self,
        message: str = "User credentials invalid.",
    ) -> None:
        """Initialize the exception with an error message.

        Args:
            message (str): Description of the authentication error.
            Defaults to "User credentials invalid."
        """
        self.message = message
        super().__init__(message)


class InvalidEmailVerificationTokenError(Exception):
    """Raised when an email verification token is invalid or expired."""


class AuthService:
    """Handle business logic to users."""

    def __init__(
        self,
        repository: UserRepository,
        email_service: EmailService,
        token_service: EmailVerificationTokenService,
    ) -> None:
        """Initialize the service with a User repository.

        Args:
            repository (UserRepository): Handle database operations for users.
            email_service (EmailService): Handles email delivery through the
             configured provider.
            token_service (EmailVerificationTokenService): Generates verification
             tokens, hashes them, and calculates their expiration timestamps.
        """
        self.repository = repository
        self.email_service = email_service
        self.token_service = token_service

    def authenticate(self, email: str, password: str) -> str:
        """Handle access token to authenticated users.

        Args:
            email (str): user email.
            password (str): user password.

        Returns:
            str: Access token.

        Raises:
            InvalidCredentialsError: Raised when user credentials are invalid.
        """
        user: User | None = self.repository.get_by_email(email)
        if (
            user is None
            or not user.is_active
            or not user.is_email_verified
            or not verify_password(
                plain_password=password,
                hashed_password=user.hashed_password,
            )
        ):
            raise InvalidCredentialsError("User credentials invalid.")
        return create_access_token(str(user.id))

    def register(
        self,
        email: str,
        password: str,
        preferred_language: EmailLanguage = EmailLanguage.EN,
    ) -> User:
        """Register a new user.

        Args:
            email (str): User email.
            password (str): Plain text password.
            preferred_language: Language used for the verification email.
            Defaults to English.

        Returns:
            User: Created user.
        """
        hashed_password = get_password_hash(password)

        verification_token = self.token_service.generate_token()
        token_hash = self.token_service.hash_token(verification_token)
        expires_at = self.token_service.get_expiration()

        user = User(
            email=email,
            hashed_password=hashed_password,
            preferred_language=preferred_language,
            is_email_verified=False,
            email_verification_token_hash=token_hash,
            email_verification_expires_at=expires_at,
        )

        created_user = self.repository.create_user(user)

        email_content = get_verification_email(
            token=verification_token,
            language=preferred_language,
        )

        self.email_service.send_email(
            to=email,
            subject=email_content.subject,
            html=email_content.html,
            text=email_content.text,
        )

        return created_user

    def verify_email(self, token: str) -> None:
        """Verify a user's email address using a verification token.

        Args:
            token (str): Raw email verification token.

        Raises:
            InvalidEmailVerificationTokenError: If the token is invalid or expired.
        """
        token_hash = self.token_service.hash_token(token)

        user = self.repository.get_by_verification_token_hash(token_hash)

        if user is None:
            raise InvalidEmailVerificationTokenError(
                "Invalid or expired verification token."
            )

        expires_at = user.email_verification_expires_at

        if (
            user.is_email_verified
            or expires_at is None
            or expires_at <= datetime.now(UTC)
        ):
            raise InvalidEmailVerificationTokenError(
                "Invalid or expired verification token."
            )

        user.is_email_verified = True
        user.email_verification_token_hash = None
        user.email_verification_expires_at = None
