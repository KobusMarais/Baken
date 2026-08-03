"""Public missions route — api-contract.md `GET /missions/current`.

constitution.md §3: the public payload must NEVER include target_location_id or
target_location_id_2 — enforced here by simply never selecting them into the
response schema, not by filtering them out after the fact.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import current_active_user
from app.db import get_async_session
from app.models import Mission
from app.scoring import get_week_bounds_utc, get_week_start
from app.schemas import MissionPublic

router = APIRouter()


def _week_ends_at(week_start) -> datetime:
    """One second before the following Monday 00:00 local, in UTC."""
    _, week_end_utc = get_week_bounds_utc(week_start)
    return week_end_utc - timedelta(seconds=1)


@router.get(
    "/current", response_model=MissionPublic | None, dependencies=[Depends(current_active_user)]
)
async def get_current_mission(session: AsyncSession = Depends(get_async_session)):
    week_start = get_week_start(datetime.now(timezone.utc))
    result = await session.execute(select(Mission).where(Mission.week_start == week_start))
    mission = result.scalar_one_or_none()
    if mission is None:
        return None

    return MissionPublic(
        id=mission.id,
        week_start=mission.week_start,
        type=mission.type,
        title=mission.title,
        riddle_text=mission.riddle_text,
        ends_at=_week_ends_at(mission.week_start),
    )
