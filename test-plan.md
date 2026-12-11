# Baken MVP — Test Plan

**Read after:** `spec.md`, `scoring-engine.md`, `api-contract.md`. **Owns:** what to test, and
— just as important — **when** to write each test. Two tiers, two gates. Fixtures are the
`FX-1/2/3` set from `spec.md` §5; reuse them everywhere, never re-declare coordinates inline.

| Tier | Covers | When to write it |
|---|---|---|
| **Unit** | Pure calculation/logic — scoring math, time-window checks, GPS radius, week logic, validation, guards | **As soon as the function is implemented** — same change, not later. |
| **End-to-end** | Full user flows through the running frontend + backend | **Only after** the whole app is built and passes the manual gate (below). |

Unit tests are cheap, fast, isolated — holding them back is exactly how the subtle scoring bugs
`constitution.md` §4 warns about ship unnoticed. E2E tests are expensive and depend on the whole
system; writing them early just means rewriting them as the app moves.

---

## 1. Unit tests — write incrementally, gate every push

**Rule:** the unit test for a function is written in the **same change** that implements the
function. By the time a feature is "done," its tests exist and pass — there is no "add tests
later" backlog.

**Pre-push gate:** wire the unit suite into a `pre-push` git hook via the
[`pre-commit`](https://pre-commit.com) framework (a boring, well-documented choice per
`constitution.md` §4) so `git push` fails locally if any unit test fails, before the branch
reaches the repo/CI.

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: pytest-unit
        name: pytest (unit tests)
        entry: pytest backend/tests/unit
        language: system
        pass_filenames: false
        stages: [pre-push]
```

Install once: `pre-commit install --hook-type pre-push`. Keep unit tests fast — **no database, no
network, no browser** (anything needing Postgres or a browser belongs in the E2E tier). Frontend
pure logic (the radius check) gets a matching Vitest file next to it, wired into a frontend
pre-push hook the same way.

**Layout mirrors source:** `backend/app/scoring.py` → `backend/tests/unit/test_scoring.py`;
`frontend/src/lib/matchLocation.js` → `frontend/src/lib/matchLocation.test.js`.

### Candidate functions (write each as it's implemented)

Signatures and boundary decisions are pinned in `scoring-engine.md` §2–§3. **Each boundary in
that table gets its own explicit test** — that is the whole point of pinning them.

**#1 `is_within_radius(...)`** — runs on **both** backend (authoritative) and frontend
(offline-first), so it needs a test on each side and both must agree.
- Exact canonical coords → match. FX-1 "near" (~30 m) → match.
- Just under 100 m → match; **exactly 100 m → match (inclusive)**; just over 100 m → no match.
- FX-1 "far" (~550 m) → no match.

**#2 `get_week_start(captured_at)`** — decides which week a tag scores against (`WEEK_TZ`,
Monday 00:00 local).
- Mid-week timestamp → that week's Monday.
- **Seconds before vs. after the local Monday 00:00 boundary → previous vs. next Monday**
  (the real edge — get the direction wrong and tags silently score against the wrong week).
- A UTC timestamp that falls in a different week once converted to `Africa/Johannesburg` → bucketed
  by local time, not UTC.

**#3 `get_active_scoring_config(captured_at, versions)`**
- One version, tag after it → that version.
- Two versions, tag between them → the **earlier** (still-active) one.
- Tag captured **exactly at** a version's `effective_from` → that version (inclusive).
- Tag captured before any version → **earliest** version + a logged warning (defined fallback).

**#4 `is_within_sync_window(captured_at, synced_at)`** — 48 h + drift.
- Synced 1 h after capture → eligible.
- Synced at **exactly 48 h** → eligible; at **48 h + 2 min** (drift) → eligible; at
  **48 h + 2 min + 1 s** → not eligible.

**#5 `is_tagged_together(tag_a, tag_b)`** — 10 min + drift, same location, different user.
- Same location, 3 min apart → match.
- Same location, **exactly 12 min** (10 + drift) apart → match; **13 min** → no match.
- **Different location, same timestamp → no match** (the case most likely to be mis-implemented
  as "just compare timestamps" — dedicated test).
- Same user, same location, within window → no match (must be different users).

**#6 `is_segment_complete(user_week_tags, target_id, target_2_id)`** — 24 h + drift.
- Both targets, 45 min apart → complete.
- Both targets, 25 h apart → not complete.
- One target + an unrelated location → not complete.

**#7 `should_score_tag(existing_same_loc_week_tags, new_tag)`**
- No prior tag at this location this week → scores.
- Prior tag at this location earlier this week → does not score again.
- Prior tag at this location but a **different week** → scores (new opportunity).

**#8 `require_admin(user)`** dependency.
- `is_admin = True` → passes. `is_admin = False` → raises 403, tested directly (no live HTTP).

**#9 Registration/login validation (frontend)** — the password/confirm + required-field logic.
- Matching passwords ≥ 8 → valid; mismatched → invalid with the right error; < 8 chars →
  invalid; blank email/password → invalid. Same rule reused by Reset password (FR-5).

**#9b Reset-password token handling (backend, added 2026-07-21)** — `POST /auth/reset-password`.
- Valid token + valid new password → 200, old password no longer works, new one logs in. Expired
  token → `400 INVALID_OR_EXPIRED_TOKEN`. Token replayed after a successful reset → same error
  (password hash changed, so the token's embedded hash no longer matches). `POST
  /auth/forgot-password` for both a registered and an unregistered email → identical 200 response
  shape (no enumeration).

**#10 Idempotent tag sync** — the `POST /tags/sync` per-item dedup on `(user_id, client_tag_id)`
(`architecture.md` §8). Unit-test the handler's dedup logic against a test DB in the **API** tier,
but the pure decision ("does this pair already exist → duplicate") can be unit-tested directly.
- New `(user, client_tag_id)` → `status: created`, scored once.
- Same pair sent twice (retried sync) → second is `status: duplicate`, no second row, no double
  score, `synced_at` unchanged.
- Same `client_tag_id` value under a **different** user → distinct tag (uniqueness is per pair).

**#11 Location soft-delete filtering** — the query behind `GET /locations`.
- Mix of active/inactive → only active returned.
- A tag referencing an inactive location still resolves when fetched by id directly; the
  inactive filter applies to the **list** endpoint only, never blocks reading a historical row.

Everything else (rendering, styling, navigation) is what `constitution.md` §4 says not to
unit-test at this size — the E2E tier covers user-visible behaviour.

---

## 2. End-to-end tests — build gate

**Do not write the E2E tests below until both are true:**

1. The full app (backend + frontend) is implemented end to end — registration, tagging,
   missions, scoring, leaderboards, admin config.
2. The building agent has manually exercised each user story's happy path (curl/httpx against
   the running API, and clicking through the PWA) and fixed anything broken (`build-plan.md`
   Phase 12).

Writing E2E code against a still-shifting app produces tests that churn and chase the
implementation instead of catching regressions. Get it working and manually verified first.

### Approach

**Primary: Playwright with mocked geolocation, against a seeded test DB.**
- Playwright sets a browser context's GPS via `context.setGeolocation({latitude, longitude})`
  after granting `geolocation` permission — this fakes match/no-match without hardware.
- Run against the real Vue PWA + FastAPI backend, backed by a **disposable** test Postgres seeded
  with exactly `FX-1/FX-2/FX-3` (not the real location list), so "within/out of range" is
  deterministic.
- Each test scopes its own data (fresh mission/scoring-config rows, or per-test transaction
  rollback) so weekly-cap and time-window logic don't bleed between tests.

**Secondary: direct API tests (pytest + httpx) for timing edge cases.** The 48 h / 10 min / 24 h
windows are faster and more precise to test by POSTing to `/tags/sync` with controlled
`captured_at` / `synced_at` than by driving a browser. Use Playwright for user-facing flows
(US-1–6, US-9), API tests for the timing stories (US-7, US-8, US-11).

### Scenarios (one per user story; same fixture IDs)

- **E2E-1 — Registration & login (US-1).** Welcome → Create account → valid submit → homepage +
  token present. Then: duplicate email → inline error, no nav; mismatched/short password → inline
  error; log out → Log in from Welcome → same authenticated homepage.
- **E2E-1b — Password reset (FR-5, added 2026-07-21).** Login → Forgot password → submit email →
  confirmation shown (no email UI to check in E2E; assert the API call and its 200, and cover the
  actual send in a backend/API test against the SendGrid client mocked out). Visit
  `/reset-password?token=<expired-or-malformed>` → invalid-link message shown, no crash.
- **E2E-2 — Solo single tag (US-2).** Geolocation = FX-2 near. Fresh user taps Tag → success
  names Cradock Pass Beacon; API shows a `tags` row. Run once with FX-2 as the riddle target
  (bonus shown) and once with no/other mission (base only).
- **E2E-3 — Out of range (US-3).** Geolocation = FX-1 far (also outside FX-2/FX-3). Tap → error;
  API shows no `tags` row. Move to FX-1 near → retry → success (recovery path).
- **E2E-4 — Solo segment (US-4).** Seed segment FX-1 → FX-2. Tag FX-1, then FX-2 45 min later
  (mock clock or explicit `captured_at`) → base + segment bonus after the second tag. An API test
  covers the > 24 h case → no segment bonus.
- **E2E-5 — Two users together (US-5).** Two contexts/users at FX-1 near within a few minutes →
  both get the together bonus (via profile/leaderboard). Extend to FX-2 for the stacked
  segment + together case. Third-user cap and different-location non-match → API tests.
- **E2E-6 — Admin mission editing (US-6).** Seeded admin → Mission Editor → change
  title/riddle/type/target(s) → save → API reflects it. "Preview as runner" → homepage shows the
  new riddle with the target **not** exposed (check the network payload too). Non-admin hitting
  `/admin` → 403/redirect, not a rendered editor.
- **API-7 — Delayed sync bonus window (US-7).** POST a tag; simulate sync at +47 h and again at
  +49 h (control the insert/`synced_at`). Bonus applied in the first, withheld in the second.
- **API-8 — Duplicate weekly tag (US-8).** POST two tags same user/location/week → only the first
  scores. A third dated into the next week → scores as new.
- **E2E-9 — Leaderboard views (US-9).** Seed scored tags across users. Assert top-10 order +
  points on This week; Last week shows a different fixed set; All-time shows cumulative. Own row
  visible even outside the top 10.
- **E2E-10 — Admin locations (US-10).** Admin adds a location → appears in `GET /locations`.
  Deactivate a fixture → drops from `GET /locations` but a tag already referencing it still
  resolves (no broken FK, no 404 on history). Non-admin equivalent calls → 403 (API test).
- **API-11 — Scoring config versioning (US-11).** Seed one version, score a tag; POST a new
  future-dated version; re-fetch the scored tag → points unchanged; a tag captured after the new
  `effective_from` → new values. POST a past-dated version → `400 INVALID_EFFECTIVE_FROM`.

### Idempotency E2E (AC-9)
Explicitly assert the batch idempotency at the API level: POST a `tags/sync` batch containing the
same `client_tag_id` twice (and re-POST the batch) → exactly one row, one score, second item
`status: duplicate`. This one check guards a whole class of bug the rest of the app assumes away.

## 3. Fixture reuse

All coordinates are defined once in `spec.md` §5 (`FX-1/2/3`, near/far). Tests import/reference
that table rather than re-declaring coordinates, so the spec, the seed, and the eventual suite
never drift apart. The seed script's dev locations (`data-model.md` §6) use the same three.
