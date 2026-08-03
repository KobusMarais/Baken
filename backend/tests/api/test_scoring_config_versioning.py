"""API-11 (US-11) — scoring config versioning (AC-8). Past-dated rejection is already
covered by test_admin_scoring_config.py; this covers the versioning behavior itself:
an already-scored past tag is unaffected by a later version, and a tag captured after
the new effective_from picks up the new values.
"""
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import delete, select, update

from app.db import async_session_maker
from app.models import Location, ScoringConfig, Tag, User
from tests.api.conftest import register


async def _promote_to_admin(email: str) -> None:
    async with async_session_maker() as session:
        await session.execute(update(User).where(User.email == email).values(is_admin=True))
        await session.commit()


async def _make_location() -> Location:
    async with async_session_maker() as session:
        location = Location(name=f"API-11 Test {uuid.uuid4()}", type="peak", latitude=0, longitude=0)
        session.add(location)
        await session.commit()
        await session.refresh(location)
        return location


async def _user_id(email: str) -> uuid.UUID:
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.email == email))
        return result.scalar_one().id


async def _make_old_config(admin_id) -> ScoringConfig:
    # A fixed, distinguishable historical config — old enough that no other test's
    # or the dev seed's config could possibly have a later-but-still-earlier-than-2024
    # effective_from to interfere with which version applies to a 2024 tag.
    async with async_session_maker() as session:
        config = ScoringConfig(
            base_points=10,
            riddle_multiplier=1,
            together_bonus=0,
            segment_bonus=0,
            effective_from=datetime(2024, 1, 1, tzinfo=timezone.utc),
            created_by=admin_id,
        )
        session.add(config)
        await session.commit()
        await session.refresh(config)
        return config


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


async def _cleanup(emails, location_id, config_ids) -> None:
    async with async_session_maker() as session:
        await session.execute(delete(Tag).where(Tag.location_id == location_id))
        await session.execute(delete(Location).where(Location.id == location_id))
        for config_id in config_ids:
            await session.execute(delete(ScoringConfig).where(ScoringConfig.id == config_id))
        for email in emails:
            await session.execute(delete(User).where(User.email == email))
        await session.commit()


async def test_new_version_leaves_past_tags_unchanged_and_applies_going_forward(client: httpx.AsyncClient):
    token_admin, email_admin = await register(client, "API 11 Admin")
    await _promote_to_admin(email_admin)
    admin_id = await _user_id(email_admin)
    old_config = await _make_old_config(admin_id)

    token_past, email_past = await register(client, "API 11 Past Tag")
    token_future, email_future = await register(client, "API 11 Future Tag")
    location = await _make_location()

    new_config_id = None
    try:
        past_captured_at = datetime(2024, 1, 15, tzinfo=timezone.utc)
        user_past_id = await _user_id(email_past)
        await _make_tag(user_past_id, location.id, past_captured_at)

        past_tags_before = (
            await client.get("/api/v1/tags/me", headers={"Authorization": f"Bearer {token_past}"})
        ).json()
        assert past_tags_before[0]["base_points"] == 10  # old_config's value

        # Admin appends a much-higher-valued future version.
        new_effective_from = datetime.now(timezone.utc) + timedelta(hours=1)
        create_resp = await client.post(
            "/api/v1/admin/scoring-config",
            headers={"Authorization": f"Bearer {token_admin}"},
            json={
                "base_points": 999,
                "riddle_multiplier": 1,
                "together_bonus": 0,
                "segment_bonus": 0,
                "effective_from": new_effective_from.isoformat(),
            },
        )
        assert create_resp.status_code == 201
        new_config_id = uuid.UUID(create_resp.json()["id"])

        # The already-scored past tag is untouched.
        past_tags_after = (
            await client.get("/api/v1/tags/me", headers={"Authorization": f"Bearer {token_past}"})
        ).json()
        assert past_tags_after[0]["base_points"] == 10

        # A tag captured after the new effective_from picks up the new values.
        # (Inserted directly — a future captured_at isn't submittable via /tags/sync.)
        user_future_id = await _user_id(email_future)
        future_captured_at = new_effective_from + timedelta(hours=2)
        await _make_tag(user_future_id, location.id, future_captured_at)

        future_tags = (
            await client.get("/api/v1/tags/me", headers={"Authorization": f"Bearer {token_future}"})
        ).json()
        assert future_tags[0]["base_points"] == 999
    finally:
        config_ids = [old_config.id] + ([new_config_id] if new_config_id else [])
        await _cleanup([email_admin, email_past, email_future], location.id, config_ids)
