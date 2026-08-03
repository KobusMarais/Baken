"""DB-touching scoring orchestration — fetches the rows app.scoring's pure functions
need and calls them. Shared by app.routes.tags and app.routes.leaderboard so both
derive a tag's points the exact same way (constitution.md §2: never stored, always
freshly derived).
"""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import CLOCK_DRIFT_TOLERANCE_MIN, TOGETHER_WINDOW_MIN
from app.models import Mission, ScoringConfig, Tag
from app.scoring import (
    TagScore,
    derive_tag_score,
    get_active_scoring_config,
    get_week_bounds_utc,
    get_week_start,
    segment_bonus_tag_id,
)


async def get_all_config_versions(session: AsyncSession) -> list[ScoringConfig]:
    result = await session.execute(select(ScoringConfig))
    return list(result.scalars().all())


async def get_mission_for_week(session: AsyncSession, week_start, cache: dict):
    if week_start not in cache:
        result = await session.execute(select(Mission).where(Mission.week_start == week_start))
        cache[week_start] = result.scalar_one_or_none()
    return cache[week_start]


async def get_user_week_tags(session: AsyncSession, user_id, week_start) -> list[Tag]:
    week_start_utc, week_end_utc = get_week_bounds_utc(week_start)
    result = await session.execute(
        select(Tag).where(
            Tag.user_id == user_id,
            Tag.captured_at >= week_start_utc,
            Tag.captured_at < week_end_utc,
        )
    )
    return list(result.scalars().all())


async def get_together_candidates(session: AsyncSession, location_id, user_id, captured_at) -> list[Tag]:
    window = timedelta(minutes=TOGETHER_WINDOW_MIN + CLOCK_DRIFT_TOLERANCE_MIN)
    result = await session.execute(
        select(Tag).where(
            Tag.location_id == location_id,
            Tag.user_id != user_id,
            Tag.captured_at >= captured_at - window,
            Tag.captured_at <= captured_at + window,
        )
    )
    return list(result.scalars().all())


async def score_tag(
    session: AsyncSession, tag: Tag, config_versions: list[ScoringConfig], mission_cache: dict
) -> TagScore:
    week_start = get_week_start(tag.captured_at)
    mission = await get_mission_for_week(session, week_start, mission_cache)
    config = get_active_scoring_config(tag.captured_at, config_versions)
    user_week_tags = await get_user_week_tags(session, tag.user_id, week_start)
    same_loc_tags = [t for t in user_week_tags if t.location_id == tag.location_id]
    together_candidates = await get_together_candidates(
        session, tag.location_id, tag.user_id, tag.captured_at
    )
    winner_id = segment_bonus_tag_id(user_week_tags, mission)
    return derive_tag_score(tag, config, mission, same_loc_tags, together_candidates, winner_id)
