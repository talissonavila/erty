from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.user_repository import UserEmailConflictError, UserRepository
from app.schemas.auth import (
    AuthResponse,
    UserRegisterRequest,
    UserRegisterResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from app.services.auth_service import (
    AuthService,
    InvalidCredentialsError,
    InvalidEmailVerificationTokenError,
)
from app.services.email_service import EmailService
from app.services.email_verification_token_service import EmailVerificationTokenService
from app.services.resend_provider import ResendProvider

router = APIRouter(prefix="/auth", tags=["authentication"])


def get_auth_service(session: Annotated[Session, Depends(get_db)]) -> AuthService:
    """Provide a AuthService instance with its repository dependency.

    Args:
        session (Annotated[Session, Depends(get_db)]): database session.

    Returns:
        AuthService: Configured AuthService instance.
    """
    repository = UserRepository(session)
    email_provider = ResendProvider()
    email_service = EmailService(email_provider)
    token_service = EmailVerificationTokenService()
    return AuthService(
        repository=repository, email_service=email_service, token_service=token_service
    )


@router.post("/login", response_model=AuthResponse, status_code=status.HTTP_200_OK)
def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthResponse:
    """Authenticate user and return an access token.

    Args:
        form_data (Annotated[OAuth2PasswordRequestForm, Depends()]): User email
        and password.
        service (Annotated[AuthService, Depends(get_auth_service)]): Handle business
        logic for users.

    Returns:
        AuthResponse: Generated access token.

    Raises:
        HTTPException: Raised when InvalidCredentialsError is raised.
    """
    try:
        user = service.authenticate(
            email=form_data.username,
            password=form_data.password,
        )
        return AuthResponse(access_token=user)
    except InvalidCredentialsError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=error.message,
        ) from error


@router.post(
    "/register",
    response_model=UserRegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    user_data: UserRegisterRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserRegisterResponse:
    """Register a new user.

    Args:
        user_data (UserRegisterRequest): Registration data.
        service (Annotated[AuthService, Depends(get_auth_service)]): Handle business
        logic for users.

    Returns:
        UserRegisterResponse: Public user information.

    Raises:
        HTTPException: Raised when the email already exists.
    """
    try:
        user = service.register(
            email=str(user_data.email),
            password=user_data.password.get_secret_value(),
            preferred_language=user_data.preferred_language,
        )
        return UserRegisterResponse(
            id=user.id,
            email=user.email,
            plan=user.plan,
            is_active=user.is_active,
        )

    except UserEmailConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=error.args[0]
        ) from error


@router.post(
    "/verify-email",
    response_model=VerifyEmailResponse,
    status_code=status.HTTP_200_OK,
)
def verify_email(
    verification_data: VerifyEmailRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> VerifyEmailResponse:
    """Verify a user's email address.

    Args:
        verification_data (VerifyEmailRequest): Verification token.
        service (Annotated[AuthService, Depends(get_auth_service)]): Handle
        email verification.

    Returns:
        VerifyEmailResponse: Verification confirmation.

    Raises:
        HTTPException: Raised when the token is invalid or expired.
    """
    try:
        service.verify_email(verification_data.token)

        return VerifyEmailResponse(message="Email successfully verified.")

    except InvalidEmailVerificationTokenError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error
