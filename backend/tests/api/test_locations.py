"""API-tier test (needs the real DB) — test-plan.md unit #11: location soft-delete filtering.

Not part of the `tests/unit` pre-push gate (that tier is DB-free); this exercises the
query behind `GET /locations` against a live Postgres instance.
"""
import uuid

import httpx
from sqlalchemy import delete

from app.db import async_session_maker
from app.models import Location, User
from tests.api.conftest import register


async def test_inactive_locations_excluded_from_public_list(client: httpx.AsyncClient):
    token, email = await register(client)
    headers = {"Authorization": f"Bearer {token}"}

    active_name = f"Active {uuid.uuid4()}"
    inactive_name = f"Inactive {uuid.uuid4()}"

    async with async_session_maker() as session:
        active = Location(name=active_name, type="peak", latitude=0, longitude=0)
        inactive = Location(
            name=inactive_name, type="peak", latitude=0, longitude=0, is_active=False
        )
        session.add_all([active, inactive])
        await session.commit()
        active_id, inactive_id = active.id, inactive.id

    try:
        resp = await client.get("/api/v1/locations", headers=headers)
        assert resp.status_code == 200
        ids = {loc["id"] for loc in resp.json()}
        assert active_id in ids
        assert inactive_id not in ids
    finally:
        async with async_session_maker() as session:
            await session.execute(delete(Location).where(Location.id.in_([active_id, inactive_id])))
            await session.execute(delete(User).where(User.email == email))
            await session.commit()
