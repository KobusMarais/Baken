"""API-tier test — test-plan.md E2E-9 / build-plan.md Phase 6 checkpoint: seed tags
across two users and confirm week / last_week / all_time return correct,
differently-scoped results, with the requesting user's own row always present.
"""
import uuid
from datetime import timedelta, timezone
from datetime import datetime as dt

import httpx
from sqlalchemy import delete, select

from app.db import async_session_maker
from app.models import Location, Tag, User
from app.scoring import get_week_bounds_utc, get_week_start
from tests.api.conftest import register


async def _make_location() -> Location:
    async with async_session_maker() as session:
        location = Location(name=f"Leaderboard Test {uuid.uuid4()}", type="peak", latitude=0, longitude=0)
        session.add(location)
        await session.commit()
        await session.refresh(location)
        return location


async def _user_id(email: str) -> uuid.UUID:
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.email == email))
        return result.scalar_one().id


async def _make_tag(user_id, location_id, captured_at) -> None:
    async with async_session_maker() as session:
        session.add(
            Tag(
                client_tag_id=uuid.uuid4(),
                user_id=user_id,
                location_id=location_id,
                captured_at=captured_at,
                latitude=0,
                longitude=0,
                synced_at=captured_at,
            )
        )
        await session.commit()


async def _cleanup(emails, location_id) -> None:
    async with async_session_maker() as session:
        await session.execute(delete(Tag).where(Tag.location_id == location_id))
        await session.execute(delete(Location).where(Location.id == location_id))
        for email in emails:
            await session.execute(delete(User).where(User.email == email))
        await session.commit()


def _row(payload, user_id) -> dict | None:
    return next((r for r in payload["top"] if r["user_id"] == str(user_id)), None)


async def test_week_last_week_all_time_are_scoped_independently(client: httpx.AsyncClient):
    token_a, email_a = await register(client, "Leaderboard A")
    token_b, email_b = await register(client, "Leaderboard B")
    location = await _make_location()
    user_a_id = await _user_id(email_a)
    user_b_id = await _user_id(email_b)

    now_week_start = get_week_start(dt.now(timezone.utc))
    this_week_utc_start, _ = get_week_bounds_utc(now_week_start)
    last_week_utc_start, _ = get_week_bounds_utc(now_week_start - timedelta(days=7))

    this_week_ts = this_week_utc_start + timedelta(days=1, hours=2)
    last_week_ts = last_week_utc_start + timedelta(days=1, hours=2)

    try:
        # A tags this week and last week; B tags only this week (well clear of A's
        # together-bonus window so base points stay predictable at 15 each).
        await _make_tag(user_a_id, location.id, this_week_ts)
        await _make_tag(user_a_id, location.id, last_week_ts)
        await _make_tag(user_b_id, location.id, this_week_ts + timedelta(hours=3))

        headers_a = {"Authorization": f"Bearer {token_a}"}
        headers_b = {"Authorization": f"Bearer {token_b}"}

        week_resp = await client.get("/api/v1/leaderboard", params={"range": "week"}, headers=headers_a)
        assert week_resp.status_code == 200
        week = week_resp.json()
        assert week["range"] == "week"
        assert week["week_start"] == str(now_week_start)
        assert _row(week, user_a_id)["points"] == 15
        assert _row(week, user_b_id)["points"] == 15
        assert week["me"]["user_id"] == str(user_a_id)
        assert week["me"]["points"] == 15

        last_week_resp = await client.get(
            "/api/v1/leaderboard", params={"range": "last_week"}, headers=headers_a
        )
        last_week = last_week_resp.json()
        assert _row(last_week, user_a_id)["points"] == 15
        assert _row(last_week, user_b_id) is None  # B has no tags last week

        # B has zero points last week but must still get their own row.
        last_week_as_b = (
            await client.get("/api/v1/leaderboard", params={"range": "last_week"}, headers=headers_b)
        ).json()
        assert last_week_as_b["me"]["user_id"] == str(user_b_id)
        assert last_week_as_b["me"]["points"] == 0
        assert last_week_as_b["me"]["rank"] == 2

        all_time_resp = await client.get(
            "/api/v1/leaderboard", params={"range": "all_time"}, headers=headers_a
        )
        all_time = all_time_resp.json()
        assert all_time["week_start"] is None
        assert _row(all_time, user_a_id)["points"] == 30  # this week + last week
        assert _row(all_time, user_b_id)["points"] == 15
    finally:
        await _cleanup([email_a, email_b], location.id)
