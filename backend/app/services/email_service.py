from app.services.email_provider import EmailProvider


class EmailService:
    """Handle email delivery through an abstract provider."""

    def __init__(self, provider: EmailProvider) -> None:
        """Initialize the service with an email provider."""
        self.provider = provider

    def send_email(
        self,
        *,
        to: str,
        subject: str,
        html: str,
        text: str,
    ) -> None:
        """Send an email through the configured provider."""
        self.provider.send_email(
            to=to,
            subject=subject,
            html=html,
            text=text,
        )
