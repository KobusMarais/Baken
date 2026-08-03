"""API-tier test — test-plan.md E2E-4's API-only case: FX-1 -> FX-2 more than 24h
apart earns no segment bonus, base points only. `synced_at` isn't client-settable via
`/tags/sync`, so both tags are inserted directly (mirrors test_leaderboard.py's pattern).
"""
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import delete, select

from app.db import async_session_maker
from app.models import Location, Mission, Tag, User
from app.scoring import get_week_start
from tests.api.conftest import register


async def _make_locations() -> tuple[Location, Location]:
    async with async_session_maker() as session:
        a = Location(name=f"Segment A {uuid.uuid4()}", type="peak", latitude=0, longitude=0)
        b = Location(name=f"Segment B {uuid.uuid4()}", type="peak", latitude=0, longitude=1)
        session.add_all([a, b])
        await session.commit()
        await session.refresh(a)
        await session.refresh(b)
        return a, b


async def _user_id(email: str) -> uuid.UUID:
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.email == email))
        return result.scalar_one().id


async def _admin_id() -> uuid.UUID:
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.is_admin.is_(True)).limit(1))
        return result.scalar_one().id


async def _make_mission(week_start, target_id, target_2_id, admin_id) -> Mission:
    async with async_session_maker() as session:
        mission = Mission(
            week_start=week_start,
            type="segment",
            title="Segment window test",
            riddle_text="...",
            target_location_id=target_id,
            target_location_id_2=target_2_id,
            created_by=admin_id,
        )
        session.add(mission)
        await session.commit()
        await session.refresh(mission)
        return mission


async def _make_tag(user_id, location_id, captured_at, synced_at) -> None:
    async with async_session_maker() as session:
        session.add(
            Tag(
                client_tag_id=uuid.uuid4(),
                user_id=user_id,
                location_id=location_id,
                captured_at=captured_at,
                latitude=0,
                longitude=0,
                synced_at=synced_at,
            )
        )
        await session.commit()


async def _cleanup(emails, mission_id, location_ids) -> None:
    async with async_session_maker() as session:
        for location_id in location_ids:
            await session.execute(delete(Tag).where(Tag.location_id == location_id))
        await session.execute(delete(Mission).where(Mission.id == mission_id))
        for location_id in location_ids:
            await session.execute(delete(Location).where(Location.id == location_id))
        for email in emails:
            await session.execute(delete(User).where(User.email == email))
        await session.commit()


async def test_segment_more_than_24h_apart_no_bonus(client: httpx.AsyncClient):
    token, email = await register(client, "Segment Window Test")
    location_a, location_b = await _make_locations()
    user_id = await _user_id(email)
    admin_id = await _admin_id()

    # A fixed historical anchor (not "now") — avoids colliding with the dev seed's
    # real mission for the actual current week (missions.week_start is unique).
    anchor = datetime(2024, 3, 4, 8, 0, tzinfo=timezone.utc)
    week_start = get_week_start(anchor)
    mission = await _make_mission(week_start, location_a.id, location_b.id, admin_id)

    try:
        captured_a = anchor
        captured_b = captured_a + timedelta(hours=36)  # > 24h apart -> no segment bonus
        await _make_tag(user_id, location_a.id, captured_a, captured_a)
        await _make_tag(user_id, location_b.id, captured_b, captured_b)

        resp = await client.get("/api/v1/tags/me", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        tags = resp.json()
        assert len(tags) == 2
        for tag in tags:
            assert tag["bonus_type"] is None
            assert tag["base_points"] == 15
            assert tag["bonus_points"] == 0
    finally:
        await _cleanup([email], mission.id, [location_a.id, location_b.id])
