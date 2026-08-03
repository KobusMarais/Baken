"""initial schema

Revision ID: 509920c69e0f
Revises:
Create Date: 2026-07-22 11:41:07.009346

Implements all of data-model.md §4 in one migration: 3 enums, 5 tables, every
index, every CHECK/UNIQUE constraint.
"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '509920c69e0f'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    op.execute("CREATE TYPE location_type AS ENUM ('peak', 'trailhead', 'other')")
    op.execute("CREATE TYPE mission_type AS ENUM ('single', 'segment')")
    op.execute("CREATE TYPE mission_direction AS ENUM ('a_to_b', 'b_to_a', 'either')")

    op.execute("""
        CREATE TABLE users (
            id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            email           VARCHAR(320)  NOT NULL UNIQUE,
            hashed_password VARCHAR(1024) NOT NULL,
            display_name    VARCHAR(80)   NOT NULL,
            is_active       BOOLEAN NOT NULL DEFAULT TRUE,
            is_verified     BOOLEAN NOT NULL DEFAULT FALSE,
            is_admin        BOOLEAN NOT NULL DEFAULT FALSE,
            created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    op.execute("""
        CREATE TABLE locations (
            id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name       VARCHAR(120) NOT NULL,
            type       location_type NOT NULL,
            latitude   DOUBLE PRECISION NOT NULL CHECK (latitude  BETWEEN  -90 AND  90),
            longitude  DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
            elevation  INTEGER,
            range      VARCHAR(80),
            is_active  BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX idx_locations_is_active ON locations (is_active)")

    op.execute("""
        CREATE TABLE missions (
            id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            week_start            DATE NOT NULL UNIQUE,
            type                  mission_type NOT NULL,
            title                 VARCHAR(160) NOT NULL,
            riddle_text           TEXT NOT NULL,
            target_location_id    INTEGER NOT NULL REFERENCES locations(id),
            target_location_id_2  INTEGER REFERENCES locations(id),
            direction             mission_direction,
            created_by            UUID NOT NULL REFERENCES users(id),
            created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),

            CONSTRAINT mission_targets_match_type CHECK (
                (type = 'single'  AND target_location_id_2 IS NULL) OR
                (type = 'segment' AND target_location_id_2 IS NOT NULL
                                  AND target_location_id_2 <> target_location_id)
            )
        )
    """)

    op.execute("""
        CREATE TABLE tags (
            id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            client_tag_id UUID NOT NULL,
            user_id       UUID NOT NULL REFERENCES users(id),
            location_id   INTEGER NOT NULL REFERENCES locations(id),
            captured_at   TIMESTAMPTZ NOT NULL,
            latitude      DOUBLE PRECISION NOT NULL CHECK (latitude  BETWEEN  -90 AND  90),
            longitude     DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
            accuracy_m    DOUBLE PRECISION,
            synced_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
            created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),

            CONSTRAINT uq_tags_user_client_tag UNIQUE (user_id, client_tag_id)
        )
    """)
    op.execute("CREATE INDEX idx_tags_user_id      ON tags (user_id)")
    op.execute("CREATE INDEX idx_tags_location_id  ON tags (location_id)")
    op.execute("CREATE INDEX idx_tags_captured_at  ON tags (captured_at)")
    op.execute("CREATE INDEX idx_tags_loc_captured ON tags (location_id, captured_at)")

    op.execute("""
        CREATE TABLE scoring_config (
            id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            base_points       INTEGER NOT NULL CHECK (base_points >= 0),
            riddle_multiplier NUMERIC(5,2) NOT NULL CHECK (riddle_multiplier >= 1),
            together_bonus    INTEGER NOT NULL CHECK (together_bonus >= 0),
            segment_bonus     INTEGER NOT NULL CHECK (segment_bonus >= 0),
            effective_from    TIMESTAMPTZ NOT NULL,
            created_by        UUID NOT NULL REFERENCES users(id),
            created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX idx_scoring_config_effective_from ON scoring_config (effective_from)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE scoring_config")
    op.execute("DROP TABLE tags")
    op.execute("DROP TABLE missions")
    op.execute("DROP TABLE locations")
    op.execute("DROP TABLE users")

    op.execute("DROP TYPE mission_direction")
    op.execute("DROP TYPE mission_type")
    op.execute("DROP TYPE location_type")
