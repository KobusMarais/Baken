"""Users routes — api-contract.md `GET /users/me`."""
from fastapi import APIRouter, Depends

from app.auth import current_active_user
from app.models import User
from app.schemas import UserMe

router = APIRouter()


@router.get("/me", response_model=UserMe)
async def get_me(user: User = Depends(current_active_user)) -> UserMe:
    return UserMe(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        is_admin=user.is_admin,
        created_at=user.created_at,
    )
