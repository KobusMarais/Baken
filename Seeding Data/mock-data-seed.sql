-- Baken — mock/dev data for ALL tables
-- Generated 2026-07-21. For local development and manual testing ONLY — never run against a
-- real deployment. Matches the schema in data-model.md §4 exactly (columns, enums, constraints).
--
-- Run order matters (FK dependencies): users → scoring_config → locations → missions → tags.
-- Assumes an EMPTY database (fresh migration, no seed.py run yet) so identity/serial columns
-- start clean and the location ids below (1–11) land where expected.
--
-- NOT included: the real ADMIN_EMAIL/ADMIN_PASSWORD bootstrap admin — that's created separately
-- by seed.py per architecture.md §7, from env vars (see local-secrets.md), and deliberately kept
-- out of any committed file. The "Dev Admin" below is a second, throwaway admin account for
-- local testing so you don't have to log in as the real admin during dev.
--
-- CAVEAT on password hashes: these are bcrypt hashes (via Python's `bcrypt` package, cost 12).
-- FastAPI-Users' default password hasher has changed across major versions (bcrypt in older
-- releases, Argon2 via `pwdlib` in newer ones — architecture.md doesn't pin an exact version).
-- If login with the plaintext passwords below fails once auth is wired up, your installed
-- FastAPI-Users is using a different hasher than bcrypt — either pin `passlib[bcrypt]` as the
-- hasher, or just re-register these users through the real `/auth/register` endpoint instead of
-- relying on this file's hashes. The plaintext passwords are listed per user for that purpose.

BEGIN;

-- =============================================================================================
-- 1) USERS
-- =============================================================================================
-- All non-admin passwords: Password123!  |  Dev Admin password: DevAdmin123!
-- (8+ chars, meets PASSWORD_MIN_LEN — spec.md FR-4)

INSERT INTO users (id, email, hashed_password, display_name, is_active, is_verified, is_admin, created_at) VALUES
    ('08b62c62-bd4b-48b7-93f6-d24a78057194', 'admin@baken.dev',            '$2b$12$xraAhmSL5edGdlqemf7rceo5QlQ/aL3tRjVoqjeZecdrsqUxdXmH6', 'Dev Admin',      TRUE, TRUE, TRUE,  now() - interval '30 days'),
    ('897a51d4-af41-4867-a87d-cf161c2a76d5', 'pieter.botha@example.com',  '$2b$12$02yufG9Cfqncx8Xcjt7DtediAbvPRsge4NIFjSmpOlLJ9PCLVg8FS', 'Pieter Botha',   TRUE, TRUE, FALSE, now() - interval '21 days'),
    ('a0711f0a-a895-42d4-bdae-a25b95c5e28d', 'annelie.dewet@example.com', '$2b$12$sWBtg4pablRRF24sGY3gHebFGxAqKEH/pjXYBVBCZJ7zSswoZrK32', 'Annelie de Wet', TRUE, TRUE, FALSE, now() - interval '20 days'),
    ('2afa23af-fdb9-4ee3-bf98-1800277da008', 'stefan.vanwyk@example.com', '$2b$12$lWU1HQTiTJx7XtF292kk0.Irom3i4AAS04YSKlGFW1bOHpTyrR30W', 'Stefan van Wyk', TRUE, TRUE, FALSE, now() - interval '18 days'),
    ('f3d6ad58-8889-455b-8cff-bfc72a66a546', 'marike.joubert@example.com','$2b$12$3DH8V2Lf6MEtCpJ0qDScrO78DVKXr7YV4O8W5xqhRTTc/t.KET/ym', 'Marike Joubert', TRUE, TRUE, FALSE, now() - interval '14 days'),
    ('f275a01d-983f-4565-a2b5-22501c70eb23', 'riaan.kruger@example.com',  '$2b$12$Qi.6VDUX1OrF1BA/PEkODOWPz1MWQ4hLLWJAb46lYd0h/8YshpEXS', 'Riaan Kruger',   TRUE, TRUE, FALSE, now() - interval '9 days'),
    ('35607805-3894-46ad-9d22-0839944b3efc', 'lindiwe.nkosi@example.com', '$2b$12$/ryMJXHt3qla0gsi.mThQuiC5RtiM9tOysmEOR.fx.1P2/j1Okf.G', 'Lindiwe Nkosi',  TRUE, TRUE, FALSE, now() - interval '5 days');

-- =============================================================================================
-- 2) SCORING_CONFIG
-- =============================================================================================
-- One version, effective from the start of the mock data window. Values match the proposed
-- starting points in data-model.md §6 / README.md (admin-tunable later, not named constants).

INSERT INTO scoring_config (base_points, riddle_multiplier, together_bonus, segment_bonus, effective_from, created_by) VALUES
    (15, 10.00, 20, 120, '2026-07-01 00:00:00+02', '08b62c62-bd4b-48b7-93f6-d24a78057194');

-- =============================================================================================
-- 3) LOCATIONS
-- =============================================================================================
-- Rows 1–9: real Outeniqua peaks from `outeniqua_peaks_seed.csv`, same order → same ids.
-- CSV → table mapping: elevation_m → elevation (direct copy, both metres/INTEGER); `source` and
-- `notes` are provenance-only and have no column here, so they're dropped on insert (kept in the
-- CSV itself as the record of where each coordinate came from). `type` values are all 'peak',
-- which is a valid `location_type` enum member — no fit issues.
-- Rows 10–11: mock trailhead/other locations (CSV has no non-peak types) so the seed set
-- exercises all three `location_type` values. Row 10 reuses spec.md FX-1's placeholder coords.

INSERT INTO locations (name, type, latitude, longitude, elevation, range) VALUES
    ('Vensterberg',            'peak',      -33.8955547, 22.3876023, 1310, 'Outeniqua'),  -- id 1
    ('Losberg',                'peak',      -33.8910153, 22.4142728,  851, 'Outeniqua'),  -- id 2
    ('Keurberg/Keurkop',       'peak',      -33.8708688, 22.4211045, 1211, 'Outeniqua'),  -- id 3
    ('George Peak',            'peak',      -33.9119567, 22.4626419, 1337, 'Outeniqua'),  -- id 4
    ('Cradock Peak',           'peak',      -33.8943440, 22.4606420, 1579, 'Outeniqua'),  -- id 5
    ('Tierkop',                'peak',      -33.9177278, 22.5144556,  779, 'Outeniqua'),  -- id 6
    ('Groenkop',                'peak',      -33.9220720, 22.5443350,  635, 'Outeniqua'),  -- id 7
    ('Vandalens Peak',         'peak',      -33.9172222, 22.4788889,  941, 'Outeniqua'),  -- id 8
    ('Melville Peak',          'peak',      -33.8931500, 22.5424926, 1301, 'Outeniqua'),  -- id 9
    ('Saasveld Trailhead',     'trailhead', -33.9430000, 22.5765000,  220, 'Outeniqua'),  -- id 10 (mock, = FX-1)
    ('Wilderness Heights Viewpoint', 'other', -33.9985000, 22.5960000, 180, 'Outeniqua'); -- id 11 (mock)

-- =============================================================================================
-- 4) MISSIONS
-- =============================================================================================
-- Three weeks: one already-scored past week, one active this week, one pre-scheduled future
-- week (segment type) — exercises upsert-on-week_start + pre-scheduling (README.md consolidation
-- log #12). Riddle text deliberately doesn't name the target (constitution.md — never leak it).

INSERT INTO missions (id, week_start, type, title, riddle_text, target_location_id, target_location_id_2, direction, created_by, created_at) VALUES
    ('c40961e5-b260-4729-abc9-6080b868d54c', '2026-07-13', 'single',  'The Giant''s Shoulder',
     'Not the range''s roof, but the shoulder beneath it — find the peak the old maps call the "big mountain."',
     2, NULL, NULL, '08b62c62-bd4b-48b7-93f6-d24a78057194', '2026-07-11 12:00:00+02'),
    ('876ce31a-c752-40a1-94a8-96ebba4088a7', '2026-07-20', 'single',  'Roof of the Outeniquas',
     'Highest point for kilometres in any direction. If your legs are burning, you''re close.',
     5, NULL, NULL, '08b62c62-bd4b-48b7-93f6-d24a78057194', '2026-07-18 12:00:00+02'),
    ('e01cff13-ae35-4388-8894-6ee2aa3daa5e', '2026-07-27', 'segment', 'Two Summits, One Day',
     'A window, and a knot beside it — tag both before the week is out.',
     1, 3, NULL, '08b62c62-bd4b-48b7-93f6-d24a78057194', '2026-07-19 09:00:00+02');

-- =============================================================================================
-- 5) TAGS (append-only event log)
-- =============================================================================================
-- Week of 2026-07-13 (mission target: Losberg, id 2):
--   Pieter + Annelie both tag Losberg ~3 min apart → riddle bonus for both, together bonus for
--   both (within TOGETHER_WINDOW_MIN = 10 min). Stefan and Marike tag other peaks → base only.
-- Week of 2026-07-20, current (mission target: Cradock Peak, id 5):
--   Lindiwe + Stefan tag Cradock Peak ~2 min apart → riddle + together bonus for both.
--   Pieter and Marike tag other peaks → base only.
-- `client_tag_id` uses gen_random_uuid() (client-generated in reality; value doesn't need to be
-- predictable here). `synced_at` defaults to insert time, which is fine for mock data — these
-- rows aren't being used to test the sync-window boundary itself.

INSERT INTO tags (client_tag_id, user_id, location_id, captured_at, latitude, longitude, accuracy_m) VALUES
    (gen_random_uuid(), '897a51d4-af41-4867-a87d-cf161c2a76d5', 2, '2026-07-14 07:15:00+02', -33.8910200, 22.4142800, 8.4),   -- Pieter → Losberg (riddle)
    (gen_random_uuid(), 'a0711f0a-a895-42d4-bdae-a25b95c5e28d', 2, '2026-07-14 07:18:00+02', -33.8910100, 22.4142600, 6.1),   -- Annelie → Losberg (riddle + together)
    (gen_random_uuid(), '2afa23af-fdb9-4ee3-bf98-1800277da008', 1, '2026-07-16 06:40:00+02', -33.8955600, 22.3876100, 11.2),  -- Stefan → Vensterberg (base)
    (gen_random_uuid(), 'f3d6ad58-8889-455b-8cff-bfc72a66a546', 4, '2026-07-19 09:00:00+02', -33.9119500, 22.4626300, 9.7),   -- Marike → George Peak (base)
    (gen_random_uuid(), '35607805-3894-46ad-9d22-0839944b3efc', 5, '2026-07-21 08:05:00+02', -33.8943500, 22.4606500, 7.3),   -- Lindiwe → Cradock Peak (riddle)
    (gen_random_uuid(), '2afa23af-fdb9-4ee3-bf98-1800277da008', 5, '2026-07-21 08:07:00+02', -33.8943300, 22.4606300, 10.5),  -- Stefan → Cradock Peak (riddle + together)
    (gen_random_uuid(), '897a51d4-af41-4867-a87d-cf161c2a76d5', 2, '2026-07-20 16:00:00+02', -33.8910100, 22.4142700, 12.9),  -- Pieter → Losberg again, new week (base)
    (gen_random_uuid(), 'f3d6ad58-8889-455b-8cff-bfc72a66a546', 6, '2026-07-20 17:30:00+02', -33.9177300, 22.5144500,  8.8);  -- Marike → Tierkop (base)

COMMIT;

-- After running: SELECT setval(pg_get_serial_sequence('locations','id'), (SELECT MAX(id) FROM locations));
-- is NOT needed here since no explicit ids were inserted for locations — identity numbering
-- continues correctly on its own. If you separately insert real coordinates with explicit ids
-- (e.g. patching row 7 "Groenkop" per its LOWER CONFIDENCE note in the CSV), leave ids as-is too.
