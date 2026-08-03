import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

location_type = Enum("peak", "trailhead", "other", name="location_type")
mission_type = Enum("single", "segment", name="mission_type")
mission_direction = Enum("a_to_b", "b_to_a", "either", name="mission_direction")


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(1024), nullable=False)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    is_active: Mapped[bool] = mapped_column(nullable=False, server_default="true")
    is_verified: Mapped[bool] = mapped_column(nullable=False, server_default="false")
    is_admin: Mapped[bool] = mapped_column(nullable=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Location(Base):
    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    type: Mapped[str] = mapped_column(location_type, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    elevation: Mapped[int | None] = mapped_column(Integer, nullable=True)
    range: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_active: Mapped[bool] = mapped_column(nullable=False, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_locations_latitude"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_locations_longitude"),
        Index("idx_locations_is_active", "is_active"),
    )


class Mission(Base):
    __tablename__ = "missions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    week_start: Mapped[date] = mapped_column(Date, unique=True, nullable=False)
    type: Mapped[str] = mapped_column(mission_type, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    riddle_text: Mapped[str] = mapped_column(Text, nullable=False)
    target_location_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("locations.id"), nullable=False
    )
    target_location_id_2: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("locations.id"), nullable=True
    )
    direction: Mapped[str | None] = mapped_column(mission_direction, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "(type = 'single' AND target_location_id_2 IS NULL) OR "
            "(type = 'segment' AND target_location_id_2 IS NOT NULL "
            "AND target_location_id_2 <> target_location_id)",
            name="mission_targets_match_type",
        ),
    )


class Tag(Base):
    """Append-only event log. Never UPDATE or DELETE — constitution.md §2."""

    __tablename__ = "tags"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    client_tag_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    location_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("locations.id"), nullable=False
    )
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    accuracy_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    synced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint("user_id", "client_tag_id", name="uq_tags_user_client_tag"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_tags_latitude"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_tags_longitude"),
        Index("idx_tags_user_id", "user_id"),
        Index("idx_tags_location_id", "location_id"),
        Index("idx_tags_captured_at", "captured_at"),
        Index("idx_tags_loc_captured", "location_id", "captured_at"),
    )


class ScoringConfig(Base):
    """Append-only versions. Never UPDATE after a version has scored a tag — constitution.md §2."""

    __tablename__ = "scoring_config"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    base_points: Mapped[int] = mapped_column(Integer, nullable=False)
    riddle_multiplier: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    together_bonus: Mapped[int] = mapped_column(Integer, nullable=False)
    segment_bonus: Mapped[int] = mapped_column(Integer, nullable=False)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("base_points >= 0", name="ck_scoring_config_base_points"),
        CheckConstraint("riddle_multiplier >= 1", name="ck_scoring_config_riddle_multiplier"),
        CheckConstraint("together_bonus >= 0", name="ck_scoring_config_together_bonus"),
        CheckConstraint("segment_bonus >= 0", name="ck_scoring_config_segment_bonus"),
        Index("idx_scoring_config_effective_from", "effective_from"),
    )
