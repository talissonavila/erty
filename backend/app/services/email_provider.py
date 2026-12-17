from typing import Protocol


class EmailProvider(Protocol):
    """Contract for email delivery providers."""

    def send_email(
        self,
        *,
        to: str,
        subject: str,
        html: str,
        text: str,
    ) -> None:
        """Send an email.

        Args:
            to (str): Recipient email address.
            subject (str): Email subject.
            html (str): HTML email content.
            text (str): Plain text email content.
        """
        ...
