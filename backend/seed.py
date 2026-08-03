"""Idempotent dev/prod seed script — architecture.md §7, data-model.md §6.

Run: python seed.py

Creates, only if missing: the first admin (from ADMIN_EMAIL/ADMIN_PASSWORD), an
initial scoring_config version, the real Outeniqua peaks, and one example mission
for the current week.
"""
import asyncio
from datetime import datetime, timedelta

from fastapi_users.password import PasswordHelper
from sqlalchemy import select

from app.config import settings
from app.constants import WEEK_TZ
from app.db import async_session_maker
from app.models import Location, Mission, ScoringConfig, User

# Real surveyed Outeniqua peaks — Seeding Data/outeniqua_peaks_seed.csv.
# (elevation in metres; source/notes are provenance-only, kept in the CSV, not the DB.)
REAL_LOCATIONS = [
    ("Vensterberg", "peak", -33.8955547, 22.3876023, 1310, "Outeniqua"),
    ("Losberg", "peak", -33.8910153, 22.4142728, 851, "Outeniqua"),
    ("Keurberg/Keurkop", "peak", -33.8708688, 22.4211045, 1211, "Outeniqua"),
    ("George Peak", "peak", -33.9119567, 22.4626419, 1337, "Outeniqua"),
    ("Cradock Peak", "peak", -33.8943440, 22.4606420, 1579, "Outeniqua"),
    ("Tierkop", "peak", -33.9177278, 22.5144556, 779, "Outeniqua"),
    ("Groenkop", "peak", -33.9220720, 22.5443350, 635, "Outeniqua"),
    ("Vandalens Peak", "peak", -33.9172222, 22.4788889, 941, "Outeniqua"),
    ("Melville Peak", "peak", -33.8931500, 22.5424926, 1301, "Outeniqua"),
]

# Proposed starting values (data-model.md §6) — admin-tunable later.
INITIAL_SCORING_CONFIG = dict(
    base_points=15,
    riddle_multiplier=10.00,
    together_bonus=20,
    segment_bonus=120,
)

password_helper = PasswordHelper()


def current_week_start() -> datetime.date:
    now_local = datetime.now(WEEK_TZ)
    monday = now_local.date() - timedelta(days=now_local.weekday())
    return monday


async def seed_admin(session) -> User:
    result = await session.execute(select(User).where(User.email == settings.admin_email))
    admin = result.scalar_one_or_none()
    if admin is not None:
        return admin

    admin = User(
        email=settings.admin_email,
        hashed_password=password_helper.hash(settings.admin_password),
        display_name="Admin",
        is_active=True,
        is_verified=True,
        is_admin=True,
    )
    session.add(admin)
    await session.flush()
    print(f"Created admin user: {admin.email}")
    return admin


async def seed_scoring_config(session, admin: User) -> None:
    result = await session.execute(select(ScoringConfig).limit(1))
    if result.scalar_one_or_none() is not None:
        return

    session.add(
        ScoringConfig(
            **INITIAL_SCORING_CONFIG,
            effective_from=datetime.now(WEEK_TZ),
            created_by=admin.id,
        )
    )
    print("Created initial scoring_config version")


async def seed_locations(session) -> None:
    result = await session.execute(select(Location).limit(1))
    if result.scalar_one_or_none() is not None:
        return

    for name, type_, lat, lon, elevation, range_ in REAL_LOCATIONS:
        session.add(
            Location(
                name=name,
                type=type_,
                latitude=lat,
                longitude=lon,
                elevation=elevation,
                range=range_,
            )
        )
    print(f"Created {len(REAL_LOCATIONS)} real Outeniqua peak locations")


async def seed_example_mission(session, admin: User) -> None:
    week_start = current_week_start()
    result = await session.execute(select(Mission).where(Mission.week_start == week_start))
    if result.scalar_one_or_none() is not None:
        return

    target = (
        await session.execute(select(Location).where(Location.name == "Cradock Peak"))
    ).scalar_one_or_none()
    if target is None:
        return

    session.add(
        Mission(
            week_start=week_start,
            type="single",
            title="Roof of the Outeniquas",
            riddle_text=(
                "Highest point for kilometres in any direction. "
                "If your legs are burning, you're close."
            ),
            target_location_id=target.id,
            created_by=admin.id,
        )
    )
    print(f"Created example mission for week {week_start}")


async def main() -> None:
    async with async_session_maker() as session:
        admin = await seed_admin(session)
        await seed_scoring_config(session, admin)
        await seed_locations(session)
        await session.flush()
        await seed_example_mission(session, admin)
        await session.commit()
    print("Seed complete.")


if __name__ == "__main__":
    asyncio.run(main())
