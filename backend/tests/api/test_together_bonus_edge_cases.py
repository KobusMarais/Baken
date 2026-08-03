"""API-tier test — test-plan.md E2E-5's API-only cases: a third runner in the same
window still gets the pair bonus but it doesn't scale up; two tags at the same
timestamp but different locations don't match at all.
"""
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import delete, select

from app.db import async_session_maker
from app.models import Location, Tag, User
from tests.api.conftest import register


async def _make_locations(n: int) -> list[Location]:
    async with async_session_maker() as session:
        locations = [
            Location(name=f"Together Test {uuid.uuid4()}", type="peak", latitude=0, longitude=i)
            for i in range(n)
        ]
        session.add_all(locations)
        await session.commit()
        for loc in locations:
            await session.refresh(loc)
        return locations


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


async def _cleanup(emails, location_ids) -> None:
    async with async_session_maker() as session:
        for location_id in location_ids:
            await session.execute(delete(Tag).where(Tag.location_id == location_id))
            await session.execute(delete(Location).where(Location.id == location_id))
        for email in emails:
            await session.execute(delete(User).where(User.email == email))
        await session.commit()


async def test_third_runner_in_same_window_gets_bonus_but_does_not_scale_up(client: httpx.AsyncClient):
    token_a, email_a = await register(client, "Together A")
    token_b, email_b = await register(client, "Together B")
    token_c, email_c = await register(client, "Together C")
    [location] = await _make_locations(1)
    user_a = await _user_id(email_a)
    user_b = await _user_id(email_b)
    user_c = await _user_id(email_c)

    base = datetime(2024, 3, 4, 9, 0, tzinfo=timezone.utc)
    try:
        await _make_tag(user_a, location.id, base)
        await _make_tag(user_b, location.id, base + timedelta(minutes=3))
        await _make_tag(user_c, location.id, base + timedelta(minutes=6))

        for token in (token_a, token_b, token_c):
            resp = await client.get("/api/v1/tags/me", headers={"Authorization": f"Bearer {token}"})
            tags = resp.json()
            assert len(tags) == 1
            assert tags[0]["bonus_type"] == "tagged_together"
            # Flat bonus regardless of group size — doesn't scale up for 3 vs 2.
            assert tags[0]["bonus_points"] == 20
    finally:
        await _cleanup([email_a, email_b, email_c], [location.id])


async def test_same_timestamp_different_location_does_not_match(client: httpx.AsyncClient):
    token_a, email_a = await register(client, "Together D")
    token_d, email_d = await register(client, "Together E")
    location_a, location_b = await _make_locations(2)
    user_a = await _user_id(email_a)
    user_d = await _user_id(email_d)

    same_instant = datetime(2024, 3, 4, 9, 0, tzinfo=timezone.utc)
    try:
        await _make_tag(user_a, location_a.id, same_instant)
        await _make_tag(user_d, location_b.id, same_instant)

        for token in (token_a, token_d):
            resp = await client.get("/api/v1/tags/me", headers={"Authorization": f"Bearer {token}"})
            tags = resp.json()
            assert len(tags) == 1
            assert tags[0]["bonus_type"] is None
            assert tags[0]["bonus_points"] == 0
    finally:
        await _cleanup([email_a, email_d], [location_a.id, location_b.id])
