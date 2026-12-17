from unittest.mock import Mock

from app.services.email_provider import EmailProvider
from app.services.email_service import EmailService


def test_send_email_delegates_to_provider() -> None:
    """Tests that the service delegates email delivery to the configured provider."""
    provider = Mock(spec=EmailProvider)
    service = EmailService(provider)

    service.send_email(
        to="user@example.com",
        subject="Email confirmation",
        html="<h1>Confirm your email</h1>",
        text="Confirm your email",
    )

    provider.send_email.assert_called_once_with(
        to="user@example.com",
        subject="Email confirmation",
        html="<h1>Confirm your email</h1>",
        text="Confirm your email",
    )


def test_send_email_propagates_provider_exception() -> None:
    """Tests that the service propagates exceptions raised by the email provider."""
    provider = Mock(spec=EmailProvider)
    provider.send_email.side_effect = RuntimeError("Email delivery failed")

    service = EmailService(provider)

    try:
        service.send_email(
            to="user@example.com",
            subject="Email confirmation",
            html="<h1>Confirm your email</h1>",
            text="Confirm your email",
        )
    except RuntimeError as exc:
        assert str(exc) == "Email delivery failed"
    else:
        raise AssertionError("Expected RuntimeError was not raised.")
