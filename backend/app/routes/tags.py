"""Tags routes — api-contract.md `Tags` section.

Points are never stored (constitution.md §2) — every response here is derived fresh
from the tags event log at request time via app.scoring.derive_tag_score.
"""
import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import current_active_user
from app.constants import CAPTURED_AT_FUTURE_TOLERANCE_MIN
from app.db import get_async_session
from app.models import Location, ScoringConfig, Tag, User
from app.scoring import TagScore, is_within_radius
from app.scoring_service import get_all_config_versions, score_tag
from app.schemas import (
    TagMeItem,
    TagSyncErrorDetail,
    TagSyncItem,
    TagSyncLocationRef,
    TagSyncRequest,
    TagSyncResponse,
    TagSyncResultItem,
)

logger = logging.getLogger(__name__)
router = APIRouter()


def _build_result(
    client_tag_id, status: str, tag: Tag, location: Location, score: TagScore
) -> TagSyncResultItem:
    return TagSyncResultItem(
        client_tag_id=client_tag_id,
        status=status,
        id=tag.id,
        location=TagSyncLocationRef(id=location.id, name=location.name),
        captured_at=tag.captured_at,
        synced_at=tag.synced_at,
        scored=score.scored,
        base_points=score.base_points,
        bonus_points=score.bonus_points,
        bonus_type=score.bonus_type,
        note=score.note,
        error=None,
    )


def _rejected(client_tag_id, code: str, message: str) -> TagSyncResultItem:
    return TagSyncResultItem(
        client_tag_id=client_tag_id,
        status="rejected",
        error=TagSyncErrorDetail(code=code, message=message),
    )


async def _sync_one(
    session: AsyncSession,
    item: TagSyncItem,
    user: User,
    config_versions: list[ScoringConfig],
    mission_cache: dict,
) -> TagSyncResultItem:
    existing = await session.execute(
        select(Tag).where(Tag.user_id == user.id, Tag.client_tag_id == item.client_tag_id)
    )
    tag = existing.scalar_one_or_none()

    if tag is not None:
        location = await session.get(Location, tag.location_id)
        score = await score_tag(session, tag, config_versions, mission_cache)
        logger.info(
            "tag_sync_duplicate",
            extra={
                "action": "tag_sync",
                "outcome": "duplicate",
                "user_id": str(user.id),
                "client_tag_id": str(item.client_tag_id),
            },
        )
        return _build_result(item.client_tag_id, "duplicate", tag, location, score)

    location = await session.get(Location, item.location_id)
    if location is None or not location.is_active:
        logger.info(
            "tag_sync_rejected",
            extra={
                "action": "tag_sync",
                "outcome": "location_not_found",
                "user_id": str(user.id),
                "client_tag_id": str(item.client_tag_id),
            },
        )
        return _rejected(item.client_tag_id, "LOCATION_NOT_FOUND", "Location not found or inactive.")

    now = datetime.now(timezone.utc)
    if item.captured_at > now + timedelta(minutes=CAPTURED_AT_FUTURE_TOLERANCE_MIN):
        logger.info(
            "tag_sync_rejected",
            extra={
                "action": "tag_sync",
                "outcome": "future_captured_at",
                "user_id": str(user.id),
                "client_tag_id": str(item.client_tag_id),
            },
        )
        return _rejected(item.client_tag_id, "VALIDATION_ERROR", "captured_at is too far in the future.")

    if not (-90 <= item.latitude <= 90) or not (-180 <= item.longitude <= 180):
        logger.info(
            "tag_sync_rejected",
            extra={
                "action": "tag_sync",
                "outcome": "invalid_coordinates",
                "user_id": str(user.id),
                "client_tag_id": str(item.client_tag_id),
            },
        )
        return _rejected(item.client_tag_id, "VALIDATION_ERROR", "Coordinates out of range.")

    if not is_within_radius(item.latitude, item.longitude, location.latitude, location.longitude):
        logger.info(
            "tag_sync_rejected",
            extra={
                "action": "tag_sync",
                "outcome": "no_location_match",
                "user_id": str(user.id),
                "client_tag_id": str(item.client_tag_id),
                "location_id": location.id,
            },
        )
        return _rejected(
            item.client_tag_id, "NO_LOCATION_MATCH", "Coordinates are not within range of this location."
        )

    tag = Tag(
        client_tag_id=item.client_tag_id,
        user_id=user.id,
        location_id=item.location_id,
        captured_at=item.captured_at,
        latitude=item.latitude,
        longitude=item.longitude,
        accuracy_m=item.accuracy_m,
    )
    session.add(tag)
    await session.commit()
    await session.refresh(tag)

    score = await score_tag(session, tag, config_versions, mission_cache)
    logger.info(
        "tag_sync_created",
        extra={
            "action": "tag_sync",
            "outcome": "created" if score.scored else "already_tagged_this_week",
            "user_id": str(user.id),
            "client_tag_id": str(item.client_tag_id),
            "location_id": location.id,
            "tag_id": str(tag.id),
        },
    )
    return _build_result(item.client_tag_id, "created", tag, location, score)


@router.post("/sync", response_model=TagSyncResponse)
async def sync_tags(
    body: TagSyncRequest,
    session: AsyncSession = Depends(get_async_session),
    user: User = Depends(current_active_user),
):
    config_versions = await get_all_config_versions(session)
    mission_cache: dict = {}
    results = [
        await _sync_one(session, item, user, config_versions, mission_cache) for item in body.tags
    ]
    return TagSyncResponse(results=results)


@router.get("/me", response_model=list[TagMeItem])
async def get_my_tags(
    limit: int = 50,
    before: datetime | None = None,
    session: AsyncSession = Depends(get_async_session),
    user: User = Depends(current_active_user),
):
    query = select(Tag).where(Tag.user_id == user.id)
    if before is not None:
        query = query.where(Tag.captured_at < before)
    query = query.order_by(Tag.captured_at.desc()).limit(limit)

    result = await session.execute(query)
    tags = list(result.scalars().all())

    config_versions = await get_all_config_versions(session)
    mission_cache: dict = {}
    items = []
    for tag in tags:
        location = await session.get(Location, tag.location_id)
        score = await score_tag(session, tag, config_versions, mission_cache)
        items.append(
            TagMeItem(
                id=tag.id,
                location=TagSyncLocationRef(id=location.id, name=location.name),
                captured_at=tag.captured_at,
                base_points=score.base_points,
                bonus_points=score.bonus_points,
                bonus_type=score.bonus_type,
                synced_at=tag.synced_at,
            )
        )
    return items
