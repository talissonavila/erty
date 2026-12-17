import hashlib
import secrets
from datetime import UTC, datetime, timedelta


class EmailVerificationTokenService:
    """Service responsible for generating and hashing email verification tokens."""

    TOKEN_EXPIRE_MINUTES = 30

    @staticmethod
    def generate_token() -> str:
        """Returns a cryptographically secure verification token."""
        return secrets.token_urlsafe(32)

    @staticmethod
    def hash_token(token: str) -> str:
        """Returns the SHA-256 hash of a verification token.

        Args:
            token (str): A verification token.
        """
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    @classmethod
    def get_expiration(cls) -> datetime:
        """Returns the token expiration date and time in UTC."""
        return datetime.now(UTC) + timedelta(minutes=cls.TOKEN_EXPIRE_MINUTES)
