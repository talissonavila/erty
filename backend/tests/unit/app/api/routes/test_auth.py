from unittest.mock import MagicMock, patch

from sqlalchemy.orm import Session

from app.api.routes.auth import get_auth_service
from app.services.auth_service import AuthService
from app.services.email_service import EmailService
from app.services.email_verification_token_service import EmailVerificationTokenService


@patch("app.api.routes.auth.ResendProvider")
def test_get_auth_service(
    mock_resend_provider: MagicMock,
) -> None:
    """
    TODO.

    Args:
        mock_resend_provider (MagicMock): TODO.
    """
    session = MagicMock(spec=Session)

    result = get_auth_service(session)

    assert isinstance(result, AuthService)
    assert isinstance(result.email_service, EmailService)
    assert isinstance(result.token_service, EmailVerificationTokenService)

    mock_resend_provider.assert_called_once_with()
