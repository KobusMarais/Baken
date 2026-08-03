"""Public locations route — api-contract.md `GET /locations`."""
import logging

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import current_active_user
from app.db import get_async_session
from app.models import Location
from app.schemas import LocationPublic

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("", response_model=list[LocationPublic], dependencies=[Depends(current_active_user)])
async def list_locations(session: AsyncSession = Depends(get_async_session)):
    result = await session.execute(
        select(Location).where(Location.is_active.is_(True)).order_by(Location.id)
    )
    return result.scalars().all()
