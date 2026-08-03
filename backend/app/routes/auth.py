"""Auth routes — api-contract.md `Auth` section.

Wraps FastAPI-Users' manager methods directly rather than its built-in routers:
the contract's response shapes and error codes (409 EMAIL_ALREADY_REGISTERED,
single-response register/login, {error:{code,message}}) don't match the library's
defaults, and architecture.md §6 calls for a small custom wrapper anyway.
"""
import logging
from types import SimpleNamespace

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi_users.exceptions import (
    InvalidPasswordException,
    InvalidResetPasswordToken,
    UserAlreadyExists,
    UserInactive,
    UserNotExists,
)

from app.auth import UserCreate, UserManager, get_jwt_strategy, get_user_manager
from app.models import User
from app.schemas import (
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UserPublic,
)

logger = logging.getLogger(__name__)
router = APIRouter()


def _to_user_public(user: User) -> UserPublic:
    return UserPublic(
        id=user.id, display_name=user.display_name, email=user.email, is_admin=user.is_admin
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest, user_manager: UserManager = Depends(get_user_manager)
) -> AuthResponse:
    user_create = UserCreate(
        email=body.email, password=body.password, display_name=body.display_name
    )
    try:
        user = await user_manager.create(user_create, safe=True)
    except UserAlreadyExists:
        logger.info("register_failed", extra={"action": "register", "outcome": "email_taken"})
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "EMAIL_ALREADY_REGISTERED", "message": "Email already registered."},
        )
    except InvalidPasswordException as exc:
        logger.info("register_failed", extra={"action": "register", "outcome": "weak_password"})
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "VALIDATION_ERROR", "message": exc.reason},
        )

    token = await get_jwt_strategy().write_token(user)
    return AuthResponse(access_token=token, user=_to_user_public(user))


@router.post("/login", response_model=AuthResponse)
async def login(
    body: LoginRequest, user_manager: UserManager = Depends(get_user_manager)
) -> AuthResponse:
    credentials = SimpleNamespace(username=body.email, password=body.password)
    user = await user_manager.authenticate(credentials)
    if user is None:
        logger.warning("login_failed", extra={"action": "login", "outcome": "invalid_credentials"})
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_CREDENTIALS", "message": "Invalid email or password."},
        )

    logger.info(
        "login_succeeded",
        extra={"action": "login", "outcome": "success", "user_id": str(user.id)},
    )
    token = await get_jwt_strategy().write_token(user)
    return AuthResponse(access_token=token, user=_to_user_public(user))


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    body: ForgotPasswordRequest, user_manager: UserManager = Depends(get_user_manager)
) -> MessageResponse:
    try:
        user = await user_manager.get_by_email(body.email)
    except UserNotExists:
        user = None

    if user is not None:
        try:
            await user_manager.forgot_password(user)
        except UserInactive:
            pass

    logger.info("forgot_password_requested", extra={"action": "forgot_password"})
    return MessageResponse(message="If that email is registered, a reset link has been sent.")


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    body: ResetPasswordRequest, user_manager: UserManager = Depends(get_user_manager)
) -> MessageResponse:
    try:
        await user_manager.reset_password(body.token, body.password)
    except (InvalidResetPasswordToken, UserNotExists, UserInactive):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_OR_EXPIRED_TOKEN", "message": "Reset link is invalid or expired."},
        )
    except InvalidPasswordException as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "VALIDATION_ERROR", "message": exc.reason},
        )

    logger.info("password_reset_completed", extra={"action": "reset_password"})
    return MessageResponse(message="Password updated.")
