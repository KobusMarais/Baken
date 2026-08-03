"""Leaderboard route — api-contract.md `Leaderboard` section.

Computed live from the tags event log every request (FR-30) — no stored running
total, no caching at MVP scale (constitution.md §2). Late-arriving tags within the
48h sync window simply change the input set on the next request (FR-31).
"""
import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import current_active_user
from app.db import get_async_session
from app.models import Tag, User
from app.scoring import get_week_bounds_utc, get_week_start
from app.scoring_service import get_all_config_versions, score_tag
from app.schemas import LeaderboardRange, LeaderboardResponse, LeaderboardRow

router = APIRouter()


def _range_week_start(range_: LeaderboardRange) -> date | None:
    """The Monday this range's window starts on, or None for all_time (unbounded)."""
    current_week_start = get_week_start(datetime.now(timezone.utc))
    if range_ == "week":
        return current_week_start
    if range_ == "last_week":
        return current_week_start - timedelta(days=7)
    return None


@router.get("", response_model=LeaderboardResponse)
async def get_leaderboard(
    range: LeaderboardRange,
    session: AsyncSession = Depends(get_async_session),
    user: User = Depends(current_active_user),
):
    week_start = _range_week_start(range)

    query = select(Tag)
    if week_start is not None:
        start_utc, end_utc = get_week_bounds_utc(week_start)
        query = query.where(Tag.captured_at >= start_utc, Tag.captured_at < end_utc)
    tags = list((await session.execute(query)).scalars().all())

    config_versions = await get_all_config_versions(session)
    mission_cache: dict = {}
    totals: dict[uuid.UUID, int] = {}
    for tag in tags:
        score = await score_tag(session, tag, config_versions, mission_cache)
        if score.scored:
            totals[tag.user_id] = totals.get(tag.user_id, 0) + score.base_points + score.bonus_points

    # "me" is always present even with zero points in this range (FR-29).
    totals.setdefault(user.id, 0)

    users_result = await session.execute(select(User).where(User.id.in_(totals.keys())))
    users_by_id = {u.id: u for u in users_result.scalars().all()}

    ranked = sorted(totals.items(), key=lambda kv: (-kv[1], users_by_id[kv[0]].created_at))
    rows = [
        LeaderboardRow(rank=i + 1, user_id=uid, display_name=users_by_id[uid].display_name, points=points)
        for i, (uid, points) in enumerate(ranked)
    ]

    me = next(row for row in rows if row.user_id == user.id)

    return LeaderboardResponse(
        range=range,
        week_start=week_start,
        top=rows[:10],
        me=me,
        eventually_consistent=True,
    )
