from unittest.mock import MagicMock, patch

import pytest

from app.services.resend_provider import ResendProvider


@patch("app.services.resend_provider.resend")
@patch("app.services.resend_provider.settings")
def test_send_email(
    mock_settings: MagicMock,
    mock_resend: MagicMock,
) -> None:
    """Test that an email is sent using the configured Resend provider.

    Verifies that the provider sends the expected payload to the Resend
    API, including the sender, recipient, subject, HTML content, and
    plain text content.
    """
    mock_settings.resend_api_key.get_secret_value.return_value = "test-api-key"
    mock_settings.resend_from_email = "no-reply@example.com"

    provider = ResendProvider()

    provider.send_email(
        to="user@example.com",
        subject="Test email",
        html="<h1>Hello</h1>",
        text="Hello",
    )

    mock_resend.Emails.send.assert_called_once_with(
        {
            "from": "no-reply@example.com",
            "to": ["user@example.com"],
            "subject": "Test email",
            "html": "<h1>Hello</h1>",
            "text": "Hello",
        }
    )


@pytest.mark.parametrize(
    ("api_key", "from_email", "expected_error"),
    [
        (None, "no-reply@example.com", "RESEND_API_KEY is not configured."),
        ("test-api-key", None, "RESEND_FROM_EMAIL is not configured."),
    ],
)
@patch("app.services.resend_provider.settings")
def test_provider_without_required_settings(
    mock_settings: MagicMock,
    api_key: str | None,
    from_email: str | None,
    expected_error: str,
) -> None:
    """Test that the provider raises an error when required settings are missing.

    Args:
        mock_settings: Mocked application settings.
        api_key: Resend API key used in the test.
        from_email: Sender email address used in the test.
        expected_error: Expected error message when configuration is missing.
    """
    mock_settings.resend_api_key = (
        MagicMock(get_secret_value=MagicMock(return_value=api_key)) if api_key else None
    )
    mock_settings.resend_from_email = from_email

    with pytest.raises(ValueError, match=expected_error):
        ResendProvider()
