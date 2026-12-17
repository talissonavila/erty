import resend

from app.core.settings import settings
from app.services.email_provider import EmailProvider


class ResendProvider(EmailProvider):
    """Email provider implementation using Resend."""

    def __init__(self) -> None:
        """Initialize Resend with application credentials."""
        if not settings.resend_api_key:
            raise ValueError("RESEND_API_KEY is not configured.")

        if not settings.resend_from_email:
            raise ValueError("RESEND_FROM_EMAIL is not configured.")

        resend.api_key = settings.resend_api_key.get_secret_value()
        self.from_email = settings.resend_from_email

    def send_email(
        self,
        *,
        to: str,
        subject: str,
        html: str,
        text: str,
    ) -> None:
        """Send an email using Resend.

        Args:
            to: Recipient email address.
            subject: Email subject.
            html: HTML email content.
            text: Plain text email content.
        """
        resend.Emails.send(
            {
                "from": self.from_email,
                "to": [to],
                "subject": subject,
                "html": html,
                "text": text,
            }
        )
