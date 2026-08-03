"""API-7 (US-7) — delayed sync still earns the bonus within the window. `synced_at`
isn't client-settable via `/tags/sync` (server sets it at insert time), so both
scenarios are inserted directly with a controlled captured_at/synced_at gap, mirroring
test_segment_bonus_window.py's pattern. Two independent tags (different users, same
mission week) rather than mutating one tag's synced_at, since the server never moves
synced_at after first insert (architecture.md §8) — that's the real invariant this
test relies on.
"""
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import delete, select

from app.db import async_session_maker
from app.models import Location, Mission, Tag, User
from app.scoring import get_week_start
from tests.api.conftest import register


async def _make_location() -> Location:
    async with async_session_maker() as session:
        location = Location(name=f"API-7 Test {uuid.uuid4()}", type="peak", latitude=0, longitude=0)
        session.add(location)
        await session.commit()
        await session.refresh(location)
        return location


async def _user_id(email: str) -> uuid.UUID:
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.email == email))
        return result.scalar_one().id


async def _make_mission(week_start, target_id, created_by) -> Mission:
    async with async_session_maker() as session:
        mission = Mission(
            week_start=week_start,
            type="single",
            title="Delayed sync window test",
            riddle_text="...",
            target_location_id=target_id,
            created_by=created_by,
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


async def _cleanup(emails, mission_id, location_id) -> None:
    async with async_session_maker() as session:
        await session.execute(delete(Tag).where(Tag.location_id == location_id))
        await session.execute(delete(Mission).where(Mission.id == mission_id))
        await session.execute(delete(Location).where(Location.id == location_id))
        for email in emails:
            await session.execute(delete(User).where(User.email == email))
        await session.commit()


async def test_sync_within_48h_gets_bonus_beyond_48h_base_only(client: httpx.AsyncClient):
    token_a, email_a = await register(client, "API 7 Within Window")
    token_b, email_b = await register(client, "API 7 Beyond Window")
    location = await _make_location()
    user_a_id = await _user_id(email_a)
    user_b_id = await _user_id(email_b)

    anchor = datetime(2024, 6, 3, 8, 0, tzinfo=timezone.utc)  # a distinct fixed Monday
    week_start = get_week_start(anchor)
    mission = await _make_mission(week_start, location.id, user_a_id)

    try:
        await _make_tag(user_a_id, location.id, anchor, anchor + timedelta(hours=47))
        await _make_tag(user_b_id, location.id, anchor, anchor + timedelta(hours=49))

        within_window = (
            await client.get("/api/v1/tags/me", headers={"Authorization": f"Bearer {token_a}"})
        ).json()
        assert within_window[0]["bonus_type"] == "riddle"
        assert within_window[0]["bonus_points"] > 0

        beyond_window = (
            await client.get("/api/v1/tags/me", headers={"Authorization": f"Bearer {token_b}"})
        ).json()
        assert beyond_window[0]["bonus_type"] is None
        assert beyond_window[0]["bonus_points"] == 0
        assert beyond_window[0]["base_points"] > 0  # base still applies
    finally:
        await _cleanup([email_a, email_b], mission.id, location.id)
