"""API-tier test — test-plan.md API-11 / build-plan.md Phase 7 checkpoint: scoring-config
is versioned (never edited in place), rejects a past `effective_from`, and a future-dated
version leaves already-scored tags unchanged (AC-8).
"""
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import delete, update

from app.db import async_session_maker
from app.models import Location, ScoringConfig, Tag, User
from tests.api.conftest import register


async def _promote_to_admin(email: str) -> None:
    async with async_session_maker() as session:
        await session.execute(update(User).where(User.email == email).values(is_admin=True))
        await session.commit()


async def _make_location() -> Location:
    async with async_session_maker() as session:
        location = Location(name=f"Admin Config Test {uuid.uuid4()}", type="peak", latitude=0, longitude=0)
        session.add(location)
        await session.commit()
        await session.refresh(location)
        return location


async def _cleanup(email: str, location_id: int, config_ids: list) -> None:
    async with async_session_maker() as session:
        await session.execute(delete(Tag).where(Tag.location_id == location_id))
        await session.execute(delete(Location).where(Location.id == location_id))
        if config_ids:
            await session.execute(delete(ScoringConfig).where(ScoringConfig.id.in_(config_ids)))
        await session.execute(delete(User).where(User.email == email))
        await session.commit()


async def test_non_admin_is_rejected(client: httpx.AsyncClient):
    token, email = await register(client)
    try:
        resp = await client.get(
            "/api/v1/admin/scoring-config", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "NOT_ADMIN"
    finally:
        async with async_session_maker() as session:
            await session.execute(delete(User).where(User.email == email))
            await session.commit()


async def test_past_effective_from_is_rejected(client: httpx.AsyncClient):
    token, email = await register(client)
    await _promote_to_admin(email)
    headers = {"Authorization": f"Bearer {token}"}
    try:
        resp = await client.post(
            "/api/v1/admin/scoring-config",
            headers=headers,
            json={
                "base_points": 20,
                "riddle_multiplier": 10,
                "together_bonus": 5,
                "segment_bonus": 10,
                "effective_from": (datetime.now(timezone.utc) - timedelta(hours=1))
                .isoformat()
                .replace("+00:00", "Z"),
            },
        )
        assert resp.status_code == 400
        assert resp.json()["error"]["code"] == "INVALID_EFFECTIVE_FROM"
    finally:
        await _cleanup(email, location_id=-1, config_ids=[])


async def test_new_future_version_does_not_change_already_scored_tag(client: httpx.AsyncClient):
    token, email = await register(client)
    await _promote_to_admin(email)
    headers = {"Authorization": f"Bearer {token}"}
    location = await _make_location()
    created_config_ids: list = []

    try:
        captured_at = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat().replace(
            "+00:00", "Z"
        )
        sync_resp = await client.post(
            "/api/v1/tags/sync",
            headers=headers,
            json={
                "tags": [
                    {
                        "client_tag_id": str(uuid.uuid4()),
                        "location_id": location.id,
                        "captured_at": captured_at,
                        "latitude": 0,
                        "longitude": 0,
                    }
                ]
            },
        )
        original_points = sync_resp.json()["results"][0]["base_points"]
        assert original_points > 0

        create_resp = await client.post(
            "/api/v1/admin/scoring-config",
            headers=headers,
            json={
                "base_points": original_points + 500,
                "riddle_multiplier": 10,
                "together_bonus": 5,
                "segment_bonus": 10,
                "effective_from": (datetime.now(timezone.utc) + timedelta(hours=1))
                .isoformat()
                .replace("+00:00", "Z"),
            },
        )
        assert create_resp.status_code == 201
        created_config_ids.append(create_resp.json()["id"])

        list_resp = await client.get("/api/v1/admin/scoring-config", headers=headers)
        versions = list_resp.json()
        assert versions[0]["id"] == create_resp.json()["id"]  # most recent effective_from first

        me_resp = await client.get("/api/v1/tags/me", headers=headers)
        assert me_resp.json()[0]["base_points"] == original_points
    finally:
        await _cleanup(email, location.id, created_config_ids)
