from pydantic import BaseModel, EmailStr, Field, SecretStr

from app.core.constants import MAXIMUM_PASSWORD_LENGTH, MINIMUM_PASSWORD_LENGTH
from app.core.enums import EmailLanguage


class AuthRequest(BaseModel):
    """Schema for log in to ERTY API."""

    email: EmailStr
    password: SecretStr


class AuthResponse(BaseModel):
    """Schema for returning a valid login credentials."""

    access_token: str
    token_type: str = "bearer"


class UserRegisterRequest(BaseModel):
    """Schema for user registration."""

    email: EmailStr
    password: SecretStr = Field(
        min_length=MINIMUM_PASSWORD_LENGTH,
        max_length=MAXIMUM_PASSWORD_LENGTH,
    )
    preferred_language: EmailLanguage = EmailLanguage.EN


class UserRegisterResponse(BaseModel):
    """Schema for returning public user information."""

    id: int
    email: EmailStr
    plan: str
    is_active: bool


class VerifyEmailRequest(BaseModel):
    """Schema for email verification."""

    token: str = Field(min_length=1)


class VerifyEmailResponse(BaseModel):
    """Schema for email verification response."""

    message: str
