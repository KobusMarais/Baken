"""API-8 (US-8) — re-tagging doesn't double-score. Two tags same user/location/week:
only the first scores. A third dated into the next week scores as new.
"""
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import delete, select

from app.db import async_session_maker
from app.models import Location, Tag, User
from tests.api.conftest import register


async def _make_location() -> Location:
    async with async_session_maker() as session:
        location = Location(name=f"API-8 Test {uuid.uuid4()}", type="peak", latitude=0, longitude=0)
        session.add(location)
        await session.commit()
        await session.refresh(location)
        return location


async def _cleanup(email, location_id) -> None:
    async with async_session_maker() as session:
        await session.execute(delete(Tag).where(Tag.location_id == location_id))
        await session.execute(delete(Location).where(Location.id == location_id))
        result = await session.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if user is not None:
            await session.execute(delete(User).where(User.id == user.id))
        await session.commit()


async def _sync(client, token, location_id, captured_at, tag_id=None):
    resp = await client.post(
        "/api/v1/tags/sync",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "tags": [
                {
                    "client_tag_id": str(tag_id or uuid.uuid4()),
                    "location_id": location_id,
                    "captured_at": captured_at.isoformat(),
                    "latitude": 0,
                    "longitude": 0,
                    "accuracy_m": 5.0,
                }
            ]
        },
    )
    assert resp.status_code == 200
    return resp.json()["results"][0]


async def test_second_same_week_tag_does_not_score_third_next_week_scores_fresh(client: httpx.AsyncClient):
    token, email = await register(client, "API 8 Test")
    location = await _make_location()

    # Far enough in the past that +8 days (the "next week" tag) is still not in
    # the future relative to real wall-clock time, regardless of when this runs.
    captured_1 = datetime.now(timezone.utc) - timedelta(days=10)
    captured_2 = captured_1 + timedelta(hours=2)  # same week, same location
    captured_3 = captured_1 + timedelta(days=8)  # next week

    try:
        first = await _sync(client, token, location.id, captured_1)
        assert first["status"] == "created"
        assert first["scored"] is True
        assert first["base_points"] > 0

        second = await _sync(client, token, location.id, captured_2)
        assert second["status"] == "created"  # the tag is still logged
        assert second["scored"] is False
        assert second["note"] == "ALREADY_TAGGED_THIS_WEEK"
        assert second["base_points"] == 0

        third = await _sync(client, token, location.id, captured_3)
        assert third["status"] == "created"
        assert third["scored"] is True
        assert third["base_points"] > 0
    finally:
        await _cleanup(email, location.id)
