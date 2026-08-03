"""FastAPI-Users setup: JWT backend, UserManager, require_admin — architecture.md §6."""
import logging
import uuid

from fastapi import Depends, HTTPException, status
from fastapi_users import BaseUserManager, FastAPIUsers, UUIDIDMixin, schemas
from fastapi_users.authentication import AuthenticationBackend, BearerTransport, JWTStrategy
from fastapi_users.db import SQLAlchemyUserDatabase
from fastapi_users.exceptions import InvalidPasswordException
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.constants import PASSWORD_MIN_LEN, RESET_TOKEN_TTL_MIN, TOKEN_TTL_DAYS
from app.db import get_async_session
from app.email import send_password_reset_email
from app.models import User

logger = logging.getLogger(__name__)


class UserCreate(schemas.BaseUserCreate):
    display_name: str


async def get_user_db(session: AsyncSession = Depends(get_async_session)):
    yield SQLAlchemyUserDatabase(session, User)


class UserManager(UUIDIDMixin, BaseUserManager[User, uuid.UUID]):
    reset_password_token_secret = settings.jwt_secret
    reset_password_token_lifetime_seconds = RESET_TOKEN_TTL_MIN * 60
    verification_token_secret = settings.jwt_secret

    async def validate_password(self, password: str, user) -> None:
        if len(password) < PASSWORD_MIN_LEN:
            raise InvalidPasswordException(
                f"Password must be at least {PASSWORD_MIN_LEN} characters."
            )

    async def on_after_register(self, user: User, request=None) -> None:
        logger.info(
            "user_registered",
            extra={"action": "register", "outcome": "success", "user_id": str(user.id)},
        )

    async def on_after_forgot_password(self, user: User, token: str, request=None) -> None:
        reset_link = f"{settings.frontend_url}/reset-password?token={token}"
        try:
            send_password_reset_email(user.email, reset_link)
        except Exception:
            # Email delivery is best-effort: the request must still respond 200 either way
            # (no account enumeration), and the token/link is still valid if the user
            # already has it some other way. The failure itself needs to be loud in logs.
            logger.error(
                "password_reset_email_failed",
                exc_info=True,
                extra={"action": "forgot_password", "outcome": "email_send_failed", "user_id": str(user.id)},
            )
            return
        logger.info(
            "password_reset_requested",
            extra={"action": "forgot_password", "outcome": "success", "user_id": str(user.id)},
        )


async def get_user_manager(user_db=Depends(get_user_db)):
    yield UserManager(user_db)


bearer_transport = BearerTransport(tokenUrl="api/v1/auth/login")


def get_jwt_strategy() -> JWTStrategy:
    return JWTStrategy(secret=settings.jwt_secret, lifetime_seconds=TOKEN_TTL_DAYS * 86400)


auth_backend = AuthenticationBackend(
    name="jwt",
    transport=bearer_transport,
    get_strategy=get_jwt_strategy,
)

fastapi_users = FastAPIUsers[User, uuid.UUID](get_user_manager, [auth_backend])

current_active_user = fastapi_users.current_user(active=True)


def require_admin(user: User = Depends(current_active_user)) -> User:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "NOT_ADMIN", "message": "Admin privileges required."},
        )
    return user
