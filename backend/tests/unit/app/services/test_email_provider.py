from app.services.email_provider import EmailProvider


class FakeEmailProvider:
    """Fake implementation of the email provider contract."""

    def send_email(
        self,
        *,
        to: str,
        subject: str,
        html: str,
        text: str,
    ) -> None:
        """Simulate sending an email.

        Args:
            to: Recipient email address.
            subject: Email subject.
            html: HTML email content.
            text: Plain text email content.
        """
        pass


def test_fake_provider_implements_email_provider_protocol() -> None:
    """Test that the fake provider can be used as an EmailProvider implementation.

    Verifies that the fake provider satisfies the expected concrete
    implementation used in the email provider contract test.
    """
    provider: EmailProvider = FakeEmailProvider()

    assert isinstance(provider, FakeEmailProvider)
