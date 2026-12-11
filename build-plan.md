# Baken MVP — Build Plan

**Read last, build from here.** This is the ordered, dependency-aware sequence to build the MVP.
Each phase produces something runnable before the next and cites the requirements (`FR-n`) and
documents it depends on so the work traces back to a source of truth. Do phases in order; within
a phase, `[P]` marks work that can run in parallel.

> **Golden rule:** don't start writing code from the requirements alone. `spec.md` is intent;
> `architecture.md`, `data-model.md`, `api-contract.md`, and `scoring-engine.md` are what make it
> buildable without guessing. Read `constitution.md` first and keep it as the guardrail — if a
> step tempts you toward a stored score total, an in-place config edit, a leaked mission target,
> a hard-deleted location, or a UTC week boundary, that's a constitution violation: stop.

Reading order before any code: `constitution.md` → `spec.md` → `architecture.md` →
`data-model.md` → `api-contract.md` → `scoring-engine.md` → `ui-ux.md` (+ open
`baken-ui-mockup.html`) → `test-plan.md` → this file.

---

## Phase 0 — Repo & tooling
- Scaffold the two-folder repo (`architecture.md` §2): `baken/backend/`, `baken/frontend/`, root
  `README.md`, `.gitignore`.
- `.env.example` in both folders: `DATABASE_URL`, `JWT_SECRET`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`,
  `CORS_ORIGINS`, `SENDGRID_API_KEY`, `EMAIL_FROM_ADDRESS`, `FRONTEND_URL`, frontend
  `VITE_API_BASE_URL`. Load config via `pydantic-settings`.
- Configure **CORS** for the Vite dev origin `http://localhost:5173` now (`architecture.md` §2).
- Install the `pre-commit` `pre-push` hook now (`test-plan.md`) — a no-op until Phase 2 adds
  tests, but one less thing to retrofit.
- **Checkpoint:** both apps boot empty; `pre-commit` is installed.

## Phase 1 — Database & migrations
- Add Alembic; write the **single initial migration** implementing **all** of `data-model.md` §4
  — enums, five tables, every index, every CHECK/UNIQUE (incl. `tags (user_id, client_tag_id)`).
- SQLAlchemy models mirror the tables; `tags` and `scoring_config` are treated as **append-only**
  in code — no update/delete paths (`constitution.md` §2). (FR-9, FR-15)
- Write `seed.py`: first admin from `ADMIN_EMAIL`/`ADMIN_PASSWORD` if none exists, an initial
  `scoring_config` version, the three `FX` locations (placeholder coords flagged TODO), optional
  example mission (`data-model.md` §6, `architecture.md` §7).
- **Checkpoint:** migration runs clean on an empty DB; seed populates it; rows inspectable via
  `psql`.

## Phase 2 — Auth & logging spine
- Stand up `logging_config.py` (structured JSON) and the `request_id` middleware **now**, before
  the first endpoint — everything after logs through it (`architecture.md` §11).
- Wire FastAPI-Users with the **JWT** backend. Build `POST /auth/register` (the auto-login
  wrapper returning `{access_token, user}`), `POST /auth/login`, `GET /users/me` exactly per
  `api-contract.md`, including the `{error:{code,message}}` envelope (override FastAPI's default
  handlers). Enforce `PASSWORD_MIN_LEN` server-side. Log success + failure at `INFO` (never the
  password). (FR-1–4)
- `require_admin` dependency; apply to every 👑 route. **Write unit #8 now.** (FR-3)
- Wire FastAPI-Users' reset-password router (`POST /auth/forgot-password`,
  `POST /auth/reset-password`); implement `on_after_forgot_password` to send the reset email via
  SendGrid. Log requests at `INFO` (never the token or password). (FR-5, `architecture.md` §6)
- **Checkpoint:** register + log in via `/docs`, get a real JWT, see the attempt in the log with a
  `request_id`. `POST /auth/forgot-password` for a real address delivers an email with a working
  reset link; using it sets a new password that then logs in.

## Phase 3 — Locations
- `GET /locations` (public, `is_active = true` only) and admin `GET/POST/PATCH /admin/locations`
  per the contract. No `DELETE` route. **Write unit #11 now.** (FR-6–9, FR-34)
- **Checkpoint:** seeded locations return from `GET /locations`; deactivating one via `PATCH`
  drops it from that list without touching the row.

## Phase 4 — Missions
- `GET /missions/current` (public — **verify by hand the response excludes `target_location_id`
  and `target_location_id_2`**, the single most important check in this phase) and admin
  `GET`/`PUT /admin/missions` (upsert on `week_start`, pre-scheduling allowed). (FR-19–21, FR-33)
- **Checkpoint:** as a non-admin, confirm via curl there's no field from which the answer can be
  derived (AC-10).

## Phase 5 — Tagging & scoring (the tested core — highest risk)
- Implement the pure functions in `scoring-engine.md` §3, **writing the matching unit test in the
  same commit** (candidates #1–#7, #10; every boundary in §2). Named constants only — no scattered
  literals. (FR-11, FR-16–17, FR-22–28)
- Implement `POST /tags/sync`: idempotent batch upsert on `(user_id, client_tag_id)`, server-set
  `synced_at` on first insert only, server-side validation + 100 m re-check, per-item
  `created/duplicate/rejected` result with scoring fields and the `ALREADY_TAGGED_THIS_WEEK`
  not-error case. Log every outcome at `INFO`. (FR-14–16, `architecture.md` §8)
- Implement `GET /tags/me` with derived per-tag points. (FR-32)
- **Checkpoint:** POST the same `client_tag_id` twice → one row, `status: duplicate` the second
  time (AC-9). This one check guards a whole class of bug.

## Phase 6 — Leaderboard
- `GET /leaderboard?range=week|last_week|all_time` — computed live via the scoring engine, top 10
  + `me` always present. (FR-29–31, AC-7)
- **Checkpoint:** seed tags across two users; confirm all three ranges return correct,
  differently-scoped results.

## Phase 7 — Scoring-config admin
- `GET/POST /admin/scoring-config` — versioned, never edits in place, rejects past
  `effective_from`. Log the admin mutation with the acting `user_id`. (FR-35, AC-8)
- **Checkpoint:** score a tag, add a new future-dated version, re-fetch the tag's points → unchanged.

> **Backend is now feature-complete against `api-contract.md`.** Run every endpoint once by hand
> (or a quick script) against the running server before touching the frontend — cheap now,
> expensive later.

## Phase 8 — Frontend shell
- Vue 3 (Composition API) + Vite; Vue Router with the nine routes (`ui-ux.md` §6); Pinia stores
  `auth`, `locations`, `pendingTags`, `mission`. Configure `vite-plugin-pwa` (manifest name
  "Baken", `theme-color` = `--forest`). (`architecture.md` §1)
- **Checkpoint:** app builds, installs as a PWA over `localhost`/HTTPS, navigation works with
  placeholder data.

## Phase 9 — Wire screens to the API
- Build each view against its real endpoint(s) per `api-contract.md` + `ui-ux.md`, replacing all
  mockup demo data. Registration/login validation → **write Vitest unit #9 alongside.** Includes
  the Forgot-password and Reset-password screens. (FR-1–5, FR-29–33)
- **Checkpoint:** register → land on Home → see the mission (**no target leak — check the network
  tab**) → open Profile. Loading/empty/error states render per `ui-ux.md` §5.

## Phase 10 — Offline & sync (build deliberately, not bolted on)
This is where `clientLog.js` earns its keep — build it alongside, not after.
- Cache `GET /locations` to IndexedDB **immediately after login/registration**, before enabling
  the Tag button (FR-18). Refresh on foreground with connectivity.
- Client-side 100 m match (`matchLocation.js`) against the cache — **write Vitest #1 using the
  same boundary cases as the backend** (the logic now lives in two places and must agree). Log
  every match to `clientLog.js`.
- Tag capture: generate `client_tag_id`, write to `pending_tags` before any network call; log GPS
  outcome (success + accuracy, permission-denied, timeout) and the queue write. (FR-10, FR-13–15)
- Sync (`sync.js`): trigger on foreground/`visibilitychange`, `online`, and a user-facing **"Sync
  now"** — **not** primarily via Background Sync API (iOS Safari). Remove from the queue only on a
  confirmed successful item; log every attempt. (FR-37, `architecture.md` §8)
- Global `window.onerror` / `unhandledrejection` → `clientLog.js`. Add the **Debug-log view** to
  Profile with "copy as text" (FR-38, `ui-ux.md` §6.7). Implement the four GPS states distinctly
  (FR-13, `ui-ux.md` §6.5).
- **Checkpoint:** airplane mode → tag → shows under Profile "Pending" → re-enable connectivity →
  moves to "Synced" without reload → forcing a re-sync creates **no** duplicate. Then open the
  Debug log and confirm every step is there in plain language — the real test that Phase 10 did
  its job.

## Phase 11 — Admin frontend
- Mission Editor, Location Manager, Scoring Config per `ui-ux.md` §6.8–6.10, each wired to its
  `/admin` endpoint. "Preview as runner" reuses Home. (FR-33–35)
- **Checkpoint:** a non-admin account genuinely cannot reach any admin screen **or** its API calls
  (not just that the link is hidden).

## Phase 12 — Manual AI-driven testing (the gate before E2E)
Walk this against the running app and fix anything that fails (`test-plan.md` §2 gate):
- Register → Home, logged in.
- Tag (real/mocked GPS) → success + correct points; far tag → correct error, no phantom row.
- Profile shows the tag in the right bucket at each stage; offline tag → back online → syncs →
  leaderboard reflects it.
- As the seeded admin: edit the mission → Home (as a runner) reflects it and **never** exposes the
  target; add + deactivate a location → gone from tagging, history still loads; add a scoring
  version → past tags unchanged.
- Every Phase 2–10 unit test passes and the pre-push hook actually blocks a deliberately broken
  commit (test it once, on purpose).

## Phase 13 — End-to-end tests
Only now, per `test-plan.md`: write the Playwright/API suite (E2E-1…E2E-10, API-7/8/11, plus the
idempotency assertion) against the fixture locations.

## Phase 14 — Deploy (two distinct sub-phases)
- **14a — Laptop, for Phase 12's real-device test.** Backend + Postgres local; open a **Cloudflare
  Tunnel / ngrok** HTTPS URL to the backend and point the **phone** at that URL, not the LAN IP —
  geolocation and the service worker silently fail over a plain LAN address. Add the tunnel origin
  to CORS. (`architecture.md` §10)
- **14b — Real hosting, once the gate passes.** Frontend as a static site, backend as a web
  service (from the `Dockerfile`), **managed** Postgres — recommended Render or Railway. Turn on
  DB backups the same day. Add the deployed frontend origin to CORS. Confirm the backend's stdout
  logs are reachable before calling this done. (`architecture.md` §10–§11)

---

## Suggested dependency order

```
0 → 1 → 2 → { 3, 4 } → 5 → 6 → 7 → [backend hand-check] → 8 → 9 → 10 → 11 → 12 → 13 → 14
```
The scoring engine (Phase 5) is the critical path — everything scoring-facing depends on it.
Build and test it before the leaderboard and sync scoring rely on it.

## Decisions that are easy to lose track of mid-build (pin these)

Each has caused a real, specific class of bug in similar apps when missed:

- **`POST /tags/sync` is idempotent on `(user_id, client_tag_id)`.** A retried sync never creates
  a second row.
- **`GET /missions/current` (and anything a non-admin can call) never includes
  `target_location_id` / `target_location_id_2`.** Grep every non-admin response schema for those
  two names before calling a phase done.
- **Locations are never hard-deleted.** No `DELETE /admin/locations/{id}`. Only `is_active`.
- **`scoring_config` rows are never edited, only inserted as new versions.** A tag's points always
  come from the version active at its own `captured_at` (inclusive boundary).
- **Week boundaries are `Africa/Johannesburg`, Monday 00:00 — not UTC.**
- **`missions` saves are an upsert on `week_start`**, not a new row per click.
- **Clock drift (`±2 min`) is one named constant applied on top of the 10 min / 24 h / 48 h
  windows** — never a second literal.
- **Sync must work without the Background Sync API.** If the only trigger you've built is a
  Background Sync registration, it's incomplete — verify foreground/visibility/online fire in a
  real browser.
- **HTTPS everywhere reachable from a phone; a LAN IP is not a secure context.** Device testing
  needs a tunnel.
- **Logging has two halves and both are required** — the client-side Debug log is not optional.
- **Unit tests ship in the same change as the function they test.** Only the E2E tier waits.
