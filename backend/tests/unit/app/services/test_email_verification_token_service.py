from datetime import UTC, datetime, timedelta

from app.services.email_verification_token_service import (
    EmailVerificationTokenService,
)


def test_generate_token_returns_unique_tokens() -> None:
    """Tests that token generation returns unique cryptographically secure strings."""
    token_1 = EmailVerificationTokenService.generate_token()
    token_2 = EmailVerificationTokenService.generate_token()

    assert isinstance(token_1, str)
    assert len(token_1) > 32
    assert token_1 != token_2


def test_hash_token_returns_sha256_hash() -> None:
    """Tests that token hashing returns the expected SHA-256 hexadecimal digest."""
    token = "38d9790f517c7fa46073aca90821d1cc5b5bebc05b815eba92bda097051ee8c9"

    token_hash = EmailVerificationTokenService.hash_token(token)

    assert token_hash == (
        "b6fb21ca1e653d607c0c0228e0cd980e675e5894facf3ab93c699734eac49ac0"
    )
    assert len(token_hash) == 64
    assert token_hash != token


def test_get_expiration_returns_datetime_30_minutes_ahead() -> None:
    """Tests that token expiration is set 30 minutes after the current UTC time."""
    before = datetime.now(UTC)

    expiration = EmailVerificationTokenService.get_expiration()

    after = datetime.now(UTC)

    assert before + timedelta(minutes=30) <= expiration
    assert expiration <= after + timedelta(minutes=30)


def test_token_expiration_duration() -> None:
    """Tests that the configured token expiration duration is 30 minutes."""
    assert EmailVerificationTokenService.TOKEN_EXPIRE_MINUTES == 30


def test_hash_token_is_deterministic() -> None:
    """Tests that hashing the same token consistently produces the same hash."""
    token = "same-token"
    token = "same-token"

    assert EmailVerificationTokenService.hash_token(
        token
    ) == EmailVerificationTokenService.hash_token(token)
