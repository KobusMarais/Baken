"""Disposable e2e test-DB reset+seed — test-plan.md §2. NOT used for dev/prod (see seed.py).

Always resets first (TRUNCATE ... CASCADE) then seeds fresh: FX-1/FX-2/FX-3 (spec.md §5 /
data-model.md §6, so fixtures and dev data agree), the first admin from ADMIN_EMAIL/
ADMIN_PASSWORD, and one scoring_config version. Run before every e2e suite run so tests never
see leftover state from a previous run.

Run: python seed_e2e.py
"""
import asyncio
from datetime import datetime, timedelta, timezone

from fastapi_users.password import PasswordHelper
from sqlalchemy import text

from app.config import settings
from app.db import async_session_maker
from app.models import Location, ScoringConfig, User

# spec.md §5 / data-model.md §6 — near/far derived at test time from these canonical coords.
FX_LOCATIONS = [
    ("Saasveld Trailhead", "trailhead", -33.9430, 22.5765, 220, "Outeniqua"),
    ("Cradock Pass Beacon", "peak", -33.9560, 22.5100, 1010, "Outeniqua"),
    ("Montagu Pass Lookout", "peak", -33.9700, 22.4600, 760, "Outeniqua"),
]

SCORING_CONFIG = dict(
    base_points=15,
    riddle_multiplier=10.00,
    together_bonus=20,
    segment_bonus=120,
)

password_helper = PasswordHelper()


async def reset(session) -> None:
    await session.execute(
        text("TRUNCATE TABLE tags, missions, scoring_config, locations, users RESTART IDENTITY CASCADE")
    )


async def seed_admin(session) -> User:
    admin = User(
        email=settings.admin_email,
        hashed_password=password_helper.hash(settings.admin_password),
        display_name="E2E Admin",
        is_active=True,
        is_verified=True,
        is_admin=True,
    )
    session.add(admin)
    await session.flush()
    return admin


async def seed_locations(session) -> list[Location]:
    locations = []
    for name, type_, lat, lon, elevation, range_ in FX_LOCATIONS:
        location = Location(
            name=name, type=type_, latitude=lat, longitude=lon, elevation=elevation, range=range_
        )
        session.add(location)
        locations.append(location)
    await session.flush()
    return locations


async def seed_scoring_config(session, admin: User) -> None:
    session.add(
        ScoringConfig(
            **SCORING_CONFIG,
            # Safely in the past so it's already effective — the API only rejects a *new*
            # config with a past effective_from; seeding the baseline directly bypasses that.
            effective_from=datetime.now(timezone.utc) - timedelta(hours=1),
            created_by=admin.id,
        )
    )


async def main() -> None:
    async with async_session_maker() as session:
        await reset(session)
        admin = await seed_admin(session)
        locations = await seed_locations(session)
        await seed_scoring_config(session, admin)
        await session.commit()

        print(f"e2e DB reset + seeded: admin={admin.email}, locations={[l.name for l in locations]}")


if __name__ == "__main__":
    asyncio.run(main())
