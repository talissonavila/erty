from pydantic import BaseModel, EmailStr, Field, SecretStr

from app.core.constants import MAXIMUM_PASSWORD_LENGTH, MINIMUM_PASSWORD_LENGTH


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


class UserRegisterResponse(BaseModel):
    """Schema for returning public user information."""

    id: int
    email: EmailStr
    plan: str
    is_active: bool
