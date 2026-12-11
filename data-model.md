# Baken MVP — Data Model & DDL

**Read after:** `architecture.md`. **Owns:** the schema. The initial Alembic migration is
**all of this file in one go** — five tables, three enums, all indexes, all constraints — not
added piecemeal later. The API shapes that read/write these tables live in `api-contract.md`;
the derivation that turns `tags` into points lives in `scoring-engine.md`.

> Two rules are load-bearing (`constitution.md` §2): `tags` is an **append-only event log**
> (never a running score), and `scoring_config` is **append-only versions** (never mutated in
> place). The DDL enforces the shape; the scoring engine enforces the derivation.

---

## 1. Entities

| Table | Purpose | Mutability |
|---|---|---|
| `users` | Accounts (FastAPI-Users base + `is_admin`, `display_name`). | Standard mutable. |
| `locations` | Admin-curated pool of taggable points. Soft-deleted via `is_active`. | Admin-mutable; never hard-deleted. |
| `missions` | One row per week: the riddle target(s). Upsert on `week_start`. | Admin-mutable. |
| `tags` | The event log: who tagged what, when, where. | **Append-only.** |
| `scoring_config` | Versioned point values. | **Append-only.** |

**Relationships**

```
users 1──∞ tags ∞──1 locations
users 1──∞ missions (created_by)
missions ∞──1 locations (target_location_id)
missions ∞──0..1 locations (target_location_id_2, segment only)
users 1──∞ scoring_config (created_by)
```

Every relationship is a direct FK — no join tables anywhere in MVP scope. Don't add a
many-to-many until a real feature needs one (there isn't one).

## 2. ERD

Paste into any Mermaid viewer (GitHub, mermaid.live, VS Code Mermaid extension).

```mermaid
erDiagram
  USERS ||--o{ TAGS : tags
  USERS ||--o{ MISSIONS : creates
  USERS ||--o{ SCORING_CONFIG : creates
  LOCATIONS ||--o{ TAGS : "tagged at"
  LOCATIONS ||--o{ MISSIONS : "target A"
  LOCATIONS ||--o{ MISSIONS : "target B (nullable)"
  USERS {
    uuid id PK
    string email UK
    string hashed_password
    string display_name
    boolean is_admin
    timestamptz created_at
  }
  LOCATIONS {
    int id PK
    string name
    enum type
    float latitude
    float longitude
    int elevation "nullable"
    string range "nullable"
    boolean is_active
    timestamptz created_at
  }
  MISSIONS {
    uuid id PK
    date week_start UK
    enum type
    string title
    text riddle_text
    int target_location_id FK
    int target_location_id_2 FK "nullable, segment only"
    enum direction "nullable, reserved"
    uuid created_by FK
    timestamptz created_at
  }
  TAGS {
    uuid id PK "server-generated"
    uuid client_tag_id "client-generated"
    uuid user_id FK
    int location_id FK
    timestamptz captured_at "device clock, authoritative"
    float latitude
    float longitude
    float accuracy_m "nullable"
    timestamptz synced_at "server-set on first insert"
    timestamptz created_at
  }
  SCORING_CONFIG {
    uuid id PK
    int base_points
    numeric riddle_multiplier
    int together_bonus
    int segment_bonus
    timestamptz effective_from
    uuid created_by FK
    timestamptz created_at
  }
```

## 3. Field notes (the decisions that matter)

- **`locations.id` is a small INTEGER identity**, not a UUID. It is a short, human-readable,
  admin-curated list referenced constantly in seed data, admin UI, and mission target selectors —
  integers keep those readable. (Every *other* PK is a UUID.)
- **`tags.id` is a server-generated UUID** (the true primary key). **`tags.client_tag_id` is a
  separate UUID generated on-device at capture** and is `UNIQUE` per `(user_id, client_tag_id)`.
  This pair is what makes sync idempotent: a lost response after a successful insert lets the
  client resend the same `client_tag_id` and get the existing row back instead of creating a
  duplicate. Keeping the server PK independent of client input avoids trusting a client-supplied
  primary key and avoids cross-user collision. (See `architecture.md` §8.)
- **`tags` is append-only** — never `UPDATE`d, never `DELETE`d. `synced_at` (server-set on first
  insert only) distinguishes "captured on-device" from "landed on the server" and is the basis
  for the 48-hour bonus-eligibility check. The client cannot set it. `captured_at` is
  client-supplied and authoritative for week membership and match windows.
- **`tags.accuracy_m`** stores the device's reported `coords.accuracy` (nullable — not every fix
  reports it). Surfaced to the user and useful in logs near the radius boundary.
- **No unique constraint enforces "one scoring tag per user/location/week."** A re-tag may
  legitimately be logged (FR-16); the *scoring engine* deduplicates for points while the log
  stays complete.
- **`locations.is_active`** (default `true`) controls whether a location is offered for new tags
  and appears in `GET /locations`. Deactivating sets it `false`; the row is never deleted, so
  historical `tags.location_id` FKs and past leaderboards stay valid. There is no `DELETE` path.
- **`missions.week_start`** is the Monday of the mission's ISO week (a `DATE`) and is `UNIQUE` —
  at most one mission per week (FR-19). Admin saves are an **upsert on `week_start`** (FR-21).
- **`missions.direction`** is a reserved nullable enum, unused in MVP matching; present now so
  directional segments can be added later without a migration.
- **`scoring_config.riddle_multiplier` is `NUMERIC(5,2)`** (not an integer) so fractional
  multipliers (e.g. 7.5×) are possible; `CHECK (>= 1)` so a "bonus" can never reduce points.
- **`scoring_config`** is versioned by `effective_from` (inclusive boundary — `architecture.md`
  §4). Never edit a row after it has scored a tag; insert a new version.

## 4. DDL (PostgreSQL 14+)

```sql
-- Extensions -----------------------------------------------------------------
-- gen_random_uuid() is built into core Postgres 13+ via pgcrypto.
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Enums ----------------------------------------------------------------------
CREATE TYPE location_type     AS ENUM ('peak', 'trailhead', 'other');
CREATE TYPE mission_type      AS ENUM ('single', 'segment');
CREATE TYPE mission_direction AS ENUM ('a_to_b', 'b_to_a', 'either');

-- Users ----------------------------------------------------------------------
-- Base columns mirror FastAPI-Users; is_admin + display_name are Baken additions.
CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           VARCHAR(320)  NOT NULL UNIQUE,
    hashed_password VARCHAR(1024) NOT NULL,
    display_name    VARCHAR(80)   NOT NULL,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    is_verified     BOOLEAN NOT NULL DEFAULT FALSE,
    is_admin        BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Locations (curated pool; soft-deleted only) --------------------------------
CREATE TABLE locations (
    id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name       VARCHAR(120) NOT NULL,
    type       location_type NOT NULL,
    latitude   DOUBLE PRECISION NOT NULL CHECK (latitude  BETWEEN  -90 AND  90),
    longitude  DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    elevation  INTEGER,                       -- metres; nullable (trailheads etc.)
    range      VARCHAR(80),                   -- e.g. 'Outeniqua'; nullable
    is_active  BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_locations_is_active ON locations (is_active);

-- Missions (one per week) ----------------------------------------------------
CREATE TABLE missions (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    week_start            DATE NOT NULL UNIQUE,        -- Monday of the ISO week (local)
    type                  mission_type NOT NULL,
    title                 VARCHAR(160) NOT NULL,
    riddle_text           TEXT NOT NULL,
    target_location_id    INTEGER NOT NULL REFERENCES locations(id),
    target_location_id_2  INTEGER REFERENCES locations(id),   -- segment only
    direction             mission_direction,          -- reserved; unused in MVP
    created_by            UUID NOT NULL REFERENCES users(id),
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- A single mission has exactly one target; a segment has two distinct targets.
    CONSTRAINT mission_targets_match_type CHECK (
        (type = 'single'  AND target_location_id_2 IS NULL) OR
        (type = 'segment' AND target_location_id_2 IS NOT NULL
                          AND target_location_id_2 <> target_location_id)
    )
);

-- Tags (append-only event log) ----------------------------------------------
-- id is server-generated; client_tag_id is client-generated and drives idempotency.
CREATE TABLE tags (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    client_tag_id UUID NOT NULL,                       -- supplied by client at capture
    user_id       UUID NOT NULL REFERENCES users(id),
    location_id   INTEGER NOT NULL REFERENCES locations(id),
    captured_at   TIMESTAMPTZ NOT NULL,                -- device clock (authoritative)
    latitude      DOUBLE PRECISION NOT NULL CHECK (latitude  BETWEEN  -90 AND  90),
    longitude     DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    accuracy_m    DOUBLE PRECISION,                    -- coords.accuracy; nullable
    synced_at     TIMESTAMPTZ NOT NULL DEFAULT now(),  -- server-set on first insert
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- Idempotency key: a retried sync of the same physical tag is a no-op, not a duplicate.
    CONSTRAINT uq_tags_user_client_tag UNIQUE (user_id, client_tag_id)
);

CREATE INDEX idx_tags_user_id      ON tags (user_id);
CREATE INDEX idx_tags_location_id  ON tags (location_id);
CREATE INDEX idx_tags_captured_at  ON tags (captured_at);
-- Together-bonus matching hits (location_id, captured_at) together:
CREATE INDEX idx_tags_loc_captured ON tags (location_id, captured_at);

-- Scoring config (append-only versions) -------------------------------------
CREATE TABLE scoring_config (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    base_points       INTEGER NOT NULL CHECK (base_points >= 0),
    riddle_multiplier NUMERIC(5,2) NOT NULL CHECK (riddle_multiplier >= 1),
    together_bonus    INTEGER NOT NULL CHECK (together_bonus >= 0),
    segment_bonus     INTEGER NOT NULL CHECK (segment_bonus >= 0),
    effective_from    TIMESTAMPTZ NOT NULL,
    created_by        UUID NOT NULL REFERENCES users(id),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_scoring_config_effective_from ON scoring_config (effective_from);
```

**Unique constraints:** `users.email`, `missions.week_start`, `tags (user_id, client_tag_id)`.
**Indexes** (add in the initial migration, not later): `locations.is_active`; `tags.user_id`,
`tags.location_id`, `tags.captured_at`, `tags (location_id, captured_at)`;
`scoring_config.effective_from`. The leaderboard and bonus-matching queries depend on these from
day one.

## 5. Key queries (reference)

**Resolve the scoring config active at a tag's capture time** (inclusive boundary,
`architecture.md` §4):

```sql
SELECT *
FROM scoring_config
WHERE effective_from <= :captured_at
ORDER BY effective_from DESC
LIMIT 1;
```

**Find the active mission for a given local ISO-week Monday:**

```sql
SELECT * FROM missions WHERE week_start = :week_start_monday;
```

**Candidate together-bonus partners for one tag** (same location, within the window incl. drift,
different user — existence is enough given the pair cap):

```sql
SELECT t2.user_id
FROM tags t2
WHERE t2.location_id = :location_id
  AND t2.user_id <> :user_id
  AND t2.captured_at BETWEEN :captured_at - INTERVAL '12 minutes'   -- 10 min + 2 min drift
                         AND :captured_at + INTERVAL '12 minutes'
LIMIT 1;
```

> The 48-hour bonus-eligibility gate (`synced_at - captured_at <= 48 h + drift`) is applied in
> the scoring engine when deciding whether a matched pair/target actually pays out — see
> `scoring-engine.md`. The `12 minutes` above is `TOGETHER_WINDOW_MIN + CLOCK_DRIFT_TOLERANCE_MIN`;
> keep it derived from the named constants, not a hard literal, in code.

## 6. Seed data (shape)

The seed script (`seed.py`) inserts, idempotently: **one admin user** from
`ADMIN_EMAIL`/`ADMIN_PASSWORD` if none exists (`architecture.md` §7), **an initial
`scoring_config` version**, **a handful of real local `locations`**, and optionally **one example
`missions` row**. Real coordinates are a separate data task; below is the shape.

```sql
-- 1) initial scoring config (proposed starting values; all admin-tunable later)
INSERT INTO scoring_config (base_points, riddle_multiplier, together_bonus, segment_bonus,
                            effective_from, created_by)
VALUES (15, 10.00, 20, 120, now(), :admin_user_id);

-- 2) locations (PLACEHOLDER coordinates — replace with surveyed Outeniqua values before
--    real-world 100 m-radius testing; the fixtures in spec.md §5 / test-plan.md reuse these)
INSERT INTO locations (name, type, latitude, longitude, elevation, range) VALUES
    ('Saasveld Trailhead',   'trailhead', -33.9430, 22.5765,  220, 'Outeniqua'),
    ('Cradock Pass Beacon',  'peak',      -33.9560, 22.5100, 1010, 'Outeniqua'),
    ('Montagu Pass Lookout', 'peak',      -33.9700, 22.4600,  760, 'Outeniqua');

-- 3) optional example single-mission for the current local week
--    (a segment example would set type='segment' and target_location_id_2)
```

> `:admin_user_id` and the current-week Monday are filled by the seed script. Placeholder
> coordinates **must** be replaced before real-world testing. Keep the seed's three locations
> aligned with `FX-1/FX-2/FX-3` in `spec.md` §5 so test fixtures and dev data agree.
