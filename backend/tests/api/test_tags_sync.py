"""API-tier test (needs the real DB) — test-plan.md unit #10: idempotent tag sync dedup
on (user_id, client_tag_id). Not part of the DB-free `tests/unit` pre-push gate.
"""
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import delete, select

from app.db import async_session_maker
from app.models import Location, Tag, User
from tests.api.conftest import register

CAPTURED_AT = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat().replace("+00:00", "Z")


async def _make_location() -> Location:
    async with async_session_maker() as session:
        location = Location(name=f"Sync Test {uuid.uuid4()}", type="peak", latitude=0, longitude=0)
        session.add(location)
        await session.commit()
        await session.refresh(location)
        return location


async def _cleanup(user_email: str, location_id: int) -> None:
    async with async_session_maker() as session:
        await session.execute(delete(Tag).where(Tag.location_id == location_id))
        await session.execute(delete(Location).where(Location.id == location_id))
        await session.execute(delete(User).where(User.email == user_email))
        await session.commit()


async def test_new_pair_is_created_and_scored_once(client: httpx.AsyncClient):
    token, email = await register(client)
    location = await _make_location()
    headers = {"Authorization": f"Bearer {token}"}
    client_tag_id = str(uuid.uuid4())

    try:
        resp = await client.post(
            "/api/v1/tags/sync",
            headers=headers,
            json={
                "tags": [
                    {
                        "client_tag_id": client_tag_id,
                        "location_id": location.id,
                        "captured_at": CAPTURED_AT,
                        "latitude": 0,
                        "longitude": 0,
                    }
                ]
            },
        )
        assert resp.status_code == 200
        result = resp.json()["results"][0]
        assert result["status"] == "created"
        assert result["scored"] is True
        assert result["base_points"] == 15

        async with async_session_maker() as session:
            rows = (
                await session.execute(select(Tag).where(Tag.client_tag_id == client_tag_id))
            ).scalars().all()
            assert len(rows) == 1
    finally:
        await _cleanup(email, location.id)


async def test_repeated_sync_is_duplicate_no_second_row_no_synced_at_change(
    client: httpx.AsyncClient,
):
    token, email = await register(client)
    location = await _make_location()
    headers = {"Authorization": f"Bearer {token}"}
    client_tag_id = str(uuid.uuid4())
    payload = {
        "tags": [
            {
                "client_tag_id": client_tag_id,
                "location_id": location.id,
                "captured_at": CAPTURED_AT,
                "latitude": 0,
                "longitude": 0,
            }
        ]
    }

    try:
        first = await client.post("/api/v1/tags/sync", headers=headers, json=payload)
        second = await client.post("/api/v1/tags/sync", headers=headers, json=payload)

        first_result = first.json()["results"][0]
        second_result = second.json()["results"][0]

        assert first_result["status"] == "created"
        assert second_result["status"] == "duplicate"
        assert second_result["id"] == first_result["id"]
        assert second_result["synced_at"] == first_result["synced_at"]

        async with async_session_maker() as session:
            rows = (
                await session.execute(select(Tag).where(Tag.client_tag_id == client_tag_id))
            ).scalars().all()
            assert len(rows) == 1
    finally:
        await _cleanup(email, location.id)


async def test_same_client_tag_id_different_user_is_distinct(client: httpx.AsyncClient):
    token_a, email_a = await register(client, "User A")
    token_b, email_b = await register(client, "User B")
    location = await _make_location()
    client_tag_id = str(uuid.uuid4())
    payload = {
        "tags": [
            {
                "client_tag_id": client_tag_id,
                "location_id": location.id,
                "captured_at": CAPTURED_AT,
                "latitude": 0,
                "longitude": 0,
            }
        ]
    }

    try:
        resp_a = await client.post(
            "/api/v1/tags/sync", headers={"Authorization": f"Bearer {token_a}"}, json=payload
        )
        resp_b = await client.post(
            "/api/v1/tags/sync", headers={"Authorization": f"Bearer {token_b}"}, json=payload
        )

        assert resp_a.json()["results"][0]["status"] == "created"
        assert resp_b.json()["results"][0]["status"] == "created"
        assert resp_a.json()["results"][0]["id"] != resp_b.json()["results"][0]["id"]

        async with async_session_maker() as session:
            rows = (
                await session.execute(select(Tag).where(Tag.client_tag_id == client_tag_id))
            ).scalars().all()
            assert len(rows) == 2
    finally:
        await _cleanup(email_a, location.id)
        async with async_session_maker() as session:
            await session.execute(delete(User).where(User.email == email_b))
            await session.commit()
