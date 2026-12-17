from app.core.enums import EmailLanguage
from app.services.email_templates.verification import (
    EmailContent,
    get_verification_email,
)


def test_get_verification_email_defaults_to_english() -> None:
    """Test that the verification email defaults to English when no language is
    provided.
    """
    result = get_verification_email(token="test-token")

    assert isinstance(result, EmailContent)
    assert result.subject == "Verify your email address - ERTY"
    assert "Welcome to ERTY!" in result.html
    assert "Use the code below to verify your email address:" in result.text
    assert "test-token" in result.html
    assert "test-token" in result.text


def test_get_verification_email_in_portuguese() -> None:
    """Test that the verification email is generated in Brazilian Portuguese."""
    result = get_verification_email(
        token="test-token",
        language=EmailLanguage.PT_BR,
    )

    assert result.subject == "Confirme seu endereço de e-mail - ERTY"
    assert "Bem-vindo ao ERTY!" in result.html
    assert "Utilize o código abaixo para confirmar seu e-mail:" in result.text
    assert "test-token" in result.html
    assert "test-token" in result.text


def test_get_verification_email_escapes_html_token() -> None:
    """Test that HTML characters in the verification token are escaped in the
    HTML content.
    """
    result = get_verification_email(token="<script>alert('xss')</script>")

    assert "<script>" not in result.html
    assert "&lt;script&gt;" in result.html
    assert "<script>alert('xss')</script>" in result.text


def test_get_verification_email_contains_expiration_message() -> None:
    """Test that the verification email contains the code expiration message."""
    result = get_verification_email(token="test-token")

    assert "This code expires in 30 minutes." in result.html
    assert "This code expires in 30 minutes." in result.text


def test_get_verification_email_uses_english_fallback() -> None:
    """Test that the verification email falls back to English for unsupported
    languages.
    """
    result = get_verification_email(
        token="test-token",
        language="unsupported",  # type: ignore[arg-type]
    )

    assert result.subject == "Verify your email address - ERTY"
