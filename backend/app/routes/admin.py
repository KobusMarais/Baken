"""Admin routes — api-contract.md `Admin` section. All require require_admin (👑)."""
import logging
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_admin
from app.db import get_async_session
from app.models import Location, Mission, ScoringConfig, User
from app.schemas import (
    LocationAdmin,
    LocationCreate,
    LocationUpdate,
    MissionAdmin,
    MissionUpsertRequest,
    ScoringConfigCreate,
    ScoringConfigPublic,
)

logger = logging.getLogger(__name__)
router = APIRouter(dependencies=[Depends(require_admin)])


@router.get("/locations", response_model=list[LocationAdmin])
async def list_all_locations(session: AsyncSession = Depends(get_async_session)):
    result = await session.execute(select(Location).order_by(Location.id))
    return result.scalars().all()


@router.post("/locations", response_model=LocationAdmin, status_code=status.HTTP_201_CREATED)
async def create_location(
    body: LocationCreate,
    session: AsyncSession = Depends(get_async_session),
    admin: User = Depends(require_admin),
):
    location = Location(**body.model_dump())
    session.add(location)
    await session.commit()
    await session.refresh(location)
    logger.info(
        "location_created",
        extra={"action": "location_create", "location_id": location.id, "user_id": str(admin.id)},
    )
    return location


@router.patch("/locations/{location_id}", response_model=LocationAdmin)
async def update_location(
    location_id: int,
    body: LocationUpdate,
    session: AsyncSession = Depends(get_async_session),
    admin: User = Depends(require_admin),
):
    location = await session.get(Location, location_id)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "LOCATION_NOT_FOUND", "message": "Location not found."},
        )

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(location, field, value)

    await session.commit()
    await session.refresh(location)
    logger.info(
        "location_updated",
        extra={"action": "location_update", "location_id": location.id, "user_id": str(admin.id)},
    )
    return location


@router.get("/missions", response_model=MissionAdmin)
async def get_mission_for_week(
    week_start: date, session: AsyncSession = Depends(get_async_session)
):
    result = await session.execute(select(Mission).where(Mission.week_start == week_start))
    mission = result.scalar_one_or_none()
    if mission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "MISSION_NOT_FOUND", "message": "No mission for that week."},
        )
    return mission


def _validation_error(message: str) -> None:
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={"code": "VALIDATION_ERROR", "message": message},
    )


@router.put("/missions", response_model=MissionAdmin)
async def upsert_mission(
    body: MissionUpsertRequest,
    session: AsyncSession = Depends(get_async_session),
    admin: User = Depends(require_admin),
):
    if body.week_start.weekday() != 0:
        _validation_error("week_start must be a Monday.")

    if body.type == "single" and body.target_location_id_2 is not None:
        _validation_error("target_location_id_2 must be null for a single mission.")
    if body.type == "segment":
        if body.target_location_id_2 is None:
            _validation_error("target_location_id_2 is required for a segment mission.")
        elif body.target_location_id_2 == body.target_location_id:
            _validation_error("target_location_id_2 must differ from target_location_id.")

    target_ids = {body.target_location_id}
    if body.target_location_id_2 is not None:
        target_ids.add(body.target_location_id_2)

    result = await session.execute(select(Location).where(Location.id.in_(target_ids)))
    active_by_id = {loc.id: loc.is_active for loc in result.scalars().all()}
    for target_id in target_ids:
        if not active_by_id.get(target_id, False):
            _validation_error(
                f"target_location_id {target_id} must reference an active location."
            )

    result = await session.execute(select(Mission).where(Mission.week_start == body.week_start))
    mission = result.scalar_one_or_none()
    if mission is None:
        mission = Mission(created_by=admin.id)
        session.add(mission)

    mission.week_start = body.week_start
    mission.type = body.type
    mission.title = body.title
    mission.riddle_text = body.riddle_text
    mission.target_location_id = body.target_location_id
    mission.target_location_id_2 = body.target_location_id_2
    mission.direction = body.direction

    await session.commit()
    await session.refresh(mission)
    logger.info(
        "mission_saved",
        extra={
            "action": "mission_upsert",
            "week_start": str(mission.week_start),
            "user_id": str(admin.id),
        },
    )
    return mission


@router.get("/scoring-config", response_model=list[ScoringConfigPublic])
async def list_scoring_config(session: AsyncSession = Depends(get_async_session)):
    result = await session.execute(
        select(ScoringConfig).order_by(ScoringConfig.effective_from.desc())
    )
    return result.scalars().all()


@router.post(
    "/scoring-config", response_model=ScoringConfigPublic, status_code=status.HTTP_201_CREATED
)
async def create_scoring_config(
    body: ScoringConfigCreate,
    session: AsyncSession = Depends(get_async_session),
    admin: User = Depends(require_admin),
):
    if body.effective_from < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "INVALID_EFFECTIVE_FROM",
                "message": "effective_from must be now or in the future.",
            },
        )

    config = ScoringConfig(**body.model_dump(), created_by=admin.id)
    session.add(config)
    await session.commit()
    await session.refresh(config)
    logger.info(
        "scoring_config_created",
        extra={
            "action": "scoring_config_create",
            "scoring_config_id": str(config.id),
            "user_id": str(admin.id),
        },
    )
    return config
