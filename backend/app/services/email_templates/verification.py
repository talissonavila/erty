from dataclasses import dataclass
from html import escape
from textwrap import dedent

from app.core.enums import EmailLanguage


@dataclass(frozen=True, slots=True)
class EmailContent:
    subject: str
    html: str
    text: str


EMAIL_TEMPLATES: dict[EmailLanguage, dict[str, str]] = {
    EmailLanguage.EN: {
        "subject": "Verify your email address - ERTY",
        "title": "Welcome to ERTY!",
        "message": "Use the code below to verify your email address:",
        "expiration": "This code expires in 30 minutes.",
    },
    EmailLanguage.PT_BR: {
        "subject": "Confirme seu endereço de e-mail - ERTY",
        "title": "Bem-vindo ao ERTY!",
        "message": "Utilize o código abaixo para confirmar seu e-mail:",
        "expiration": "Este código expira em 30 minutos.",
    },
}


def get_verification_email(
    token: str,
    language: EmailLanguage = EmailLanguage.EN,
) -> EmailContent:
    """Build an email verification message in the requested language.

    Args:
        token (str): Verification code sent to the user.
        language (EmailLanguage): Language used to generate the email.
            Defaults to English (EN).

    Returns:
        EmailContent: An object containing the email subject, HTML content,
        and plain-text content.
    """
    template = EMAIL_TEMPLATES.get(language, EMAIL_TEMPLATES[EmailLanguage.EN])

    safe_token = escape(token)

    html = dedent(f"""
        <h1>{template["title"]}</h1>
        <p>{template["message"]}</p>
        <strong>{safe_token}</strong>
        <p>{template["expiration"]}</p>
    """).strip()

    text = (
        f"{template['title']}\n{template['message']}\n{token}\n{template['expiration']}"
    )

    return EmailContent(
        subject=template["subject"],
        html=html,
        text=text,
    )
