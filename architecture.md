# Baken MVP — Architecture & Technical Decisions (HOW)

**Read after:** `constitution.md`, `spec.md`. **Owns:** the stack, repo layout, and every
ambiguity the requirements deliberately leave at the behavioural level. Where a topic has a
document of its own (`data-model.md`, `api-contract.md`, `scoring-engine.md`), this file
points there rather than repeating it — **one source of truth per fact**.

> Every decision here exists because leaving it open would let an implementing agent invent
> something inconsistent, or something that quietly breaks on a real phone on a real trail.
> Treat it as binding, same as the requirements. Everything here obeys `constitution.md`.

---

## 1. Stack (pinned — do not substitute)

Chosen to be **boring and well-documented** (`constitution.md` §4) and pinned so two build
sessions can't drift onto different-but-reasonable choices.

### Backend

| Piece | Choice | Notes |
|---|---|---|
| Language / framework | **Python 3.11+ / FastAPI (async)** | Auto OpenAPI docs at `/docs`; the deliberate learning surface. |
| Auth | **FastAPI-Users**, JWT bearer backend | Register/login/hashing/JWT. Single `users` table + `is_admin`. 30-day token, no refresh flow. |
| DB | **PostgreSQL 14+ (plain, no PostGIS)** | The only geo math is one Haversine 100 m check in app code. |
| ORM / driver | **SQLAlchemy 2.x (async) + asyncpg** | Alembic for migrations. |
| Validation | **Pydantic** (ships with FastAPI) | One request + one response schema per endpoint, matching `api-contract.md` field-for-field. |
| Logging | **stdlib `logging`, structured JSON lines** | Never bare `print()`. See §11. |
| Email | **SendGrid** (`sendgrid` Python SDK) | Transactional email for password reset only (§6). Chosen over Resend/Postmark for the widest tutorial/documentation coverage — consistent with `constitution.md` §4's "boring over novel." Free tier covers MVP volume comfortably. |

### Frontend

| Piece | Choice | Notes |
|---|---|---|
| Framework | **Vue 3, Composition API** | Already-comfortable stack; Composition API pinned for consistency. |
| Build tool | **Vite** | What `vite-plugin-pwa` hooks into. |
| State | **Pinia** | One store each: `auth`, `locations`, `pendingTags`, `mission`. |
| Routing | **Vue Router** | Routes match the nine screens in `spec.md` §7. |
| PWA / SW | **`vite-plugin-pwa`** | Manifest + app-shell precache + update-detection out of the box (handles the "stale cached JS weeks later" problem). Do **not** hand-roll a service worker. |
| Offline store | **IndexedDB via `idb`** | Holds the pending-tag queue, cached locations, cached mission, the JWT, and the client log. |

### Testing & tooling

| Piece | Choice | Notes |
|---|---|---|
| Backend tests | **pytest** (+ httpx for API tests) | Unit tests write-alongside; see `test-plan.md`. |
| Frontend unit | **Vitest** | For genuinely pure logic (e.g. the client-side radius check). |
| E2E | **Playwright**, mocked geolocation | Built only after the gate in `test-plan.md`. |
| Pre-push gate | **`pre-commit`** framework, `pre-push` stage | Runs the unit suite before code reaches the repo. |

### Deployment

Static frontend + FastAPI web service + **managed** Postgres, each a separate service; HTTPS
mandatory everywhere (§10). Recommended host once past the laptop phase: **Render or Railway**.
Backend gets a `Dockerfile` regardless of host.

---

## 2. Repo layout

Single repo, two top-level folders — simplest structure for a one-person project.

```
baken/
  backend/
    app/
      main.py               # FastAPI app, CORS, exception handlers, router registration
      config.py             # pydantic-settings; loads env (DATABASE_URL, JWT_SECRET, ADMIN_*, CORS origins)
      db.py                 # async engine/session
      models.py             # SQLAlchemy models — one class per data-model.md table
      schemas.py            # Pydantic request/response models — mirror api-contract.md
      auth.py               # FastAPI-Users setup, JWT backend, require_admin dependency
      routes/
        auth.py  locations.py  missions.py  tags.py  leaderboard.py  admin.py
      scoring.py            # PURE functions — see scoring-engine.md (the tested core)
      logging_config.py     # structured logging setup (§11)
      middleware.py         # request_id generation, threaded into every log line
    alembic/versions/       # one initial migration = all of data-model.md
    tests/unit/  tests/api/
    seed.py                 # real locations + first admin from ADMIN_EMAIL/ADMIN_PASSWORD
    Dockerfile
    .env.example
  frontend/
    src/
      stores/               # Pinia: auth, locations, pendingTags, mission
      views/                # Welcome, Login, Register, Home, Tag, Leaderboard, Profile, Admin*
      lib/
        matchLocation.js    # client-side 100 m radius check (mirrors backend is_within_radius)
        idb.js              # IndexedDB wrapper
        sync.js             # sync triggers: foreground/visibilitychange/online + manual
        clientLog.js        # writes client_log store; global error/rejection handlers
      router/
    tests/unit/  e2e/       # Vitest; Playwright (after the gate)
    .env.example
  docker-compose.yml        # OPTIONAL — self-hosted-VPS path only; omit for Render/Railway
  .pre-commit-config.yaml
  README.md
```

- Config via env vars; `.env` gitignored, `.env.example` committed to document required keys
  (`DATABASE_URL`, `JWT_SECRET`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `SENDGRID_API_KEY`,
  `EMAIL_FROM_ADDRESS`, `FRONTEND_URL`, frontend `VITE_API_BASE_URL`).
- **CORS** is configured from the start to allow the Vite dev origin (`http://localhost:5173`)
  — a classic first stumbling block; set it up before it becomes a mystery "failed to fetch."
  Production adds the deployed frontend origin (and, during device testing, the tunnel origin).

---

## 3. Architecture at a glance

```
Phone (Vue PWA, HTTPS only)
  ├─ Service worker (vite-plugin-pwa): caches app shell for offline use
  ├─ IndexedDB: pending_tags queue · cached locations · cached mission · JWT · client_log
  ├─ On tap: read GPS + clock → match against cached locations (Haversine, 100 m)
  │          → show success/error immediately → enqueue tag locally with client_tag_id
  └─ When online (foreground / online event / "Sync now"): POST queued tags to
        /api/v1/tags/sync (idempotent) → clear accepted+duplicates from the queue
        │
        ▼
FastAPI backend (/api/v1)
  ├─ auth: register (auto-login) / login / me
  ├─ locations: GET (public, active only)                     admin: GET/POST/PATCH under /admin
  ├─ missions: GET /current (targets hidden)                  admin: GET/PUT under /admin
  ├─ scoring-config:                                          admin: GET/POST under /admin
  ├─ tags: POST /sync (idempotent batch) · GET /me
  └─ leaderboard: GET ?range=week|last_week|all_time (derived, live)
        │
        ▼
PostgreSQL: users · locations · missions · tags (event log) · scoring_config (versioned)
```

No caching/materialisation of scores at MVP scale — leaderboards compute live per request via
the scoring engine.

---

## 4. Time & week boundaries

- **Timezone: `Africa/Johannesburg` (UTC+2, no DST) everywhere a "week" is computed.** Store
  `captured_at` / `synced_at` as UTC (standard). Week-bucketing converts to local time *before*
  deciding which week a timestamp falls in. This is `WEEK_TZ` — one constant.
- **Week starts Monday 00:00 local.** `missions.week_start` is a `DATE` (the Monday). A tag's
  week = the Monday on/before its `captured_at` (converted to local first). See
  `scoring-engine.md` `get_week_start`.
- **Clock-drift tolerance: `CLOCK_DRIFT_TOLERANCE_MIN` = 2 minutes**, applied *on top of* the
  fixed windows — the 10-minute together check effectively accepts ~12 minutes, the 24-hour and
  48-hour windows widen by 2 minutes likewise. Implemented as **one named constant** used
  everywhere a time-window comparison happens, never copy-pasted.
- **`scoring_config.effective_from` boundary is inclusive.** A tag with `captured_at >=
  effective_from` uses that version (the row with the greatest `effective_from` that is `<=
  captured_at`).

## 5. Security — never leak the mission answer

Location *proximity* matching (is this GPS point near any location) is client-side against the
public, cached `locations` list — fine, that list is meant to be public.

**Mission/riddle-target matching must never follow that pattern.**
`missions.target_location_id` / `target_location_id_2` are the riddle answer. If any non-admin
payload includes them, a user reads the answer from their browser's network tab and the whole
mechanic collapses.

- The public `GET /missions/current` returns `title`, `riddle_text`, `type`, `week_start`,
  `ends_at` — **never** target ids.
- Matching a tag against the mission target happens **server-side only**, inside the scoring
  engine, never shipped to the client.
- Admin endpoints (`is_admin` required) are the **only** place target ids are ever returned.
- Verification: grep every non-admin response schema for `target_location_id` before calling a
  phase done (`build-plan.md` checklist).

## 6. Auth

- **Transport: JWT bearer** (FastAPI-Users' JWT backend), not cookie sessions — plays more
  predictably with a PWA's fetch calls (including retried/queued ones) and avoids CSRF plumbing
  for an API-only backend.
- **Token lifetime: 30 days, no refresh-token flow** — a deliberate MVP simplification for a
  small trusted group (documented so it isn't "fixed" into unplanned complexity later). Store
  the token in IndexedDB alongside the offline state (consistency, not an XSS claim).
- **Registration auto-logs the user in.** `POST /auth/register` returns `{access_token, user}`
  in one response (matching the mockup and `api-contract.md`). FastAPI-Users' default
  `/register` returns only the user object; achieving the single-response shape needs a small
  custom wrapper — call the library's registration logic, then mint a token the same way login
  does, and return both. This is normal FastAPI-Users usage; **check the library's current docs
  for the exact helper** before wiring it, since its API shifts between versions.
- **Password policy:** `PASSWORD_MIN_LEN` = 8, enforced client-side (before submit) **and**
  server-side (FastAPI-Users config). The register form also checks password == confirm.
- **Password reset (added 2026-07-21):** use FastAPI-Users' built-in reset-password router
  (`get_reset_password_router`) rather than hand-rolling token storage — it's already part of
  the pinned auth library, generates a **stateless, signed JWT** reset token (no new DB table),
  and the token self-invalidates once the password changes because it embeds a hash of the
  current password. Lifetime: `RESET_TOKEN_TTL_MIN` = 60 minutes (`README.md` glossary),
  set via `reset_password_token_lifetime_seconds`.
  - `POST /auth/forgot-password {email}` always returns 200 regardless of whether the email is
    registered (no account enumeration). If it exists, `UserManager.on_after_forgot_password`
    fires and sends the email via **SendGrid** with a link to
    `{FRONTEND_URL}/reset-password?token=<token>`.
  - `POST /auth/reset-password {token, password}` validates the token and sets the new password
    (still subject to `PASSWORD_MIN_LEN`); invalid/expired token → `400
    INVALID_OR_EXPIRED_TOKEN`.
  - New env vars: `SENDGRID_API_KEY`, `EMAIL_FROM_ADDRESS`, `FRONTEND_URL` (for building the
    link). Add to `.env.example` alongside the existing vars (§7).
  - **Email verification at registration remains out of scope** (`constitution.md` §5) — this is
    password reset only, not a verify-your-email flow.

## 7. First admin bootstrap

There is no in-app path to create the first admin. The **seed script** (already needed for
locations) creates one admin account from `ADMIN_EMAIL` / `ADMIN_PASSWORD` env vars if one
doesn't already exist. Document these in `.env.example`. Later admins are made by an existing
admin flipping `is_admin` in the DB.

## 8. Tag sync — idempotency & offline strategy

- **Every tag gets a client-generated `client_tag_id` (UUID) at capture**, before any network
  call. `POST /api/v1/tags/sync` is a **batch** endpoint (the client flushes its whole queue),
  **idempotent per item on `(user_id, client_tag_id)`**: an item whose pair already exists
  returns the existing row (as a `duplicate`), never inserts twice. Without this, a dropped
  response on a flaky trailhead connection makes the client retry and the server ends up with two
  rows for one physical tag — polluting counts and producing spurious self-matches. See
  `api-contract.md` `POST /tags/sync` and `data-model.md`.
- **Server sets `synced_at = now()` on first insert only.** A replayed sync of an existing tag
  does not move `synced_at` (so it can't be used to dodge the 48 h cutoff). `captured_at` is
  client-supplied and authoritative; `synced_at` is server-supplied and authoritative.
- **Sync triggers (in order of reliability):** (1) app foreground / `visibilitychange` → visible
  while online; (2) the `online` event; (3) an explicit user-visible **"Sync now"** action. **Do
  not rely on the Web Background Sync API** — iOS Safari doesn't implement it, so a
  Background-Sync-only PWA silently never syncs for a large share of trail runners. Background
  Sync registration is fine only as an *additional* nice-to-have.
- **Server re-checks the 100 m match on sync** as a light integrity check; a tag that isn't
  within radius of its claimed location is rejected (`NO_LOCATION_MATCH`, 422). The client's
  on-device match is for instant UX, not the source of truth.

## 9. Local client-side state (IndexedDB)

- Store `pending_tags`: `client_tag_id` (key), `location_id`, `captured_at`, `latitude`,
  `longitude`, `accuracy`, `sync_attempts`, `last_attempt_at`.
- Store `client_log` (separate; see §11), `locations_cache`, `mission_cache`, `auth` (JWT).
- Profile "Synced" list = `GET /tags/me` (server is source of truth once synced). "Pending" list
  = everything still in `pending_tags`. **On successful sync, remove the row from `pending_tags`**
  — never keep a mirrored synced copy, so the two lists can't disagree about which bucket a tag
  is in. A tag that keeps failing stays under "Pending" and retries indefinitely on the triggers
  above; no separate "failed" state for MVP.
- **Locations are cached to IndexedDB immediately after login/registration**, before the Tag
  button is enabled, and refreshed on every foreground with connectivity. If there's no cached
  copy and the device is offline, the Tag screen says so plainly rather than silently failing.

## 10. Deployment & hosting

**HTTPS is required everywhere the app is reachable from a phone — non-negotiable, and it
starts earlier than you'd think.** Both `navigator.geolocation` and service-worker registration
are blocked on insecure origins. The only browser exception is `localhost` itself — a LAN
address like `http://192.168.1.50` does **not** count as secure.

### Phase A — local laptop (for the device-testing gate)

- Backend + frontend on the laptop, tested **from that laptop's browser**, works on plain HTTP
  (`localhost` gets the secure-context exception).
- Testing **from a real phone** against the laptop's LAN IP does **not** get that exception —
  geolocation and the SW silently fail. And phone GPS testing is the single most important test
  this app has.
- **Fix:** run a free tunnel (**Cloudflare Tunnel** `cloudflared`, or **ngrok**) to get a real
  HTTPS URL pointing at the laptop; point the phone at the tunnel URL, not the LAN IP. Add the
  tunnel origin to CORS. Run Postgres locally (native or a `docker run postgres` container) —
  disposable data this phase.

### Phase B — real hosting (once the gate passes)

**Recommendation: a small PaaS (Render or Railway), not raw AWS/GCP.**

| | Render / Railway (recommended) | Self-hosted VPS (Hetzner/DO + Compose + Caddy) | Raw AWS/GCP (EC2 + VPC + RDS) |
|---|---|---|---|
| HTTPS | Automatic | You configure (Caddy makes it near-automatic) | You configure (ACM/LB or Caddy) |
| Postgres backups | One checkbox | You own it entirely | Included with RDS/Cloud SQL, you configure |
| Ops burden | Lowest — git push to deploy | Real — OS patching, DB, disk monitoring | Highest — VPC/subnets, security groups, IAM, LB + certs |
| Cost at this scale | Low, predictable (~free–$15/mo) | Cheapest compute, your time is the cost | Usually more once RDS+LB+egress add up; easy to overspend |
| Fit | Matches the "boring, avoid premature complexity" philosophy | Fine if you want the infra-ops learning | Overkill; complexity itself is the risk |

If a hyperscaler is wanted anyway, prefer its **managed layer** (Cloud Run + Cloud SQL, or App
Runner + RDS) over hand-rolled VMs.

**Three focused services, not one box:**
- **Frontend** — `vite build` static output on a static host (Render/Railway static site, or
  Cloudflare Pages/Netlify). Independent deploy lifecycle.
- **Backend** — the FastAPI app as a long-running web service, built from the `Dockerfile`.
- **Database** — always a **managed** Postgres (Render/Railway managed PG, Neon/Supabase, or
  RDS/Cloud SQL) — backups and patching being someone else's job is worth more than it costs
  here. Production just adds the frontend's real origin to the CORS allow-list.

**Containerisation:** backend `Dockerfile` regardless of host (parity + portability). Frontend
needs no container (static output). Don't containerise your own Postgres except on the VPS path.
The full `docker-compose.yml` (backend + Postgres + Caddy) is only for the self-hosted-VPS path;
omit it entirely on Render/Railway.

**Backups:** turn on managed-Postgres daily snapshots from the first real deploy. Losing the
only copy of everyone's tag history is obvious in hindsight and free to prevent.

## 11. Logging & error visibility

Two halves, **both required** — server logs alone can't explain a failure that happened entirely
on the phone (GPS/IndexedDB/sync) while offline.

### Server-side

- **Log every user-triggered mutating action at `INFO`:** registration (success/failure +
  reason), login (success/failure), every tag sync outcome (accepted, duplicate,
  already-tagged-this-week, no-match, location-not-found — all of them, not just failures), and
  every admin mutation (mission save, location add/deactivate, scoring-config version added,
  with the acting `user_id`).
- **Log every unhandled exception / 5xx at `ERROR`** with stack trace and request context.
- **Log repeated auth failures at `WARNING`** (visibility only; anti-abuse is out of scope).
- **Don't log routine reads at `INFO`** (`GET /locations`, `/missions/current`, `/leaderboard`)
  — `DEBUG` only, to keep the signal clean.
- **Structure:** JSON lines via stdlib `logging` (never `print()`). Each entry carries at least:
  timestamp, a per-request `request_id` (generated in middleware, threaded through), `user_id`
  if authenticated, action, outcome, and relevant ids (`location_id`, `client_tag_id`, …). Never
  log the password.
- **Where:** stdout locally; once hosted, a platform that captures/searches stdout (Render,
  Railway both do) — one more point for that hosting choice.

### Client-side (the more important half here)

- **Log, wrapped around every relevant client action:** each GPS capture attempt + outcome
  (success + `coords.accuracy`, permission-denied, timeout); the local 100 m match result and
  which cached list it ran against; every `pending_tags` write; every sync attempt (trigger +
  success/failure + HTTP status); and any uncaught JS error / unhandled promise rejection (via
  `window.onerror` / `unhandledrejection`, so a silent crash still leaves a trace).
- **Where:** a dedicated `client_log` IndexedDB store, separate from `pending_tags`. Each entry:
  timestamp, category, outcome, context (location attempted, online/offline state, error).
  **Cap and rotate** (e.g. most recent 200 entries or last 14 days, whichever is smaller).
- **Make it visible in-app** — a plain-language "Debug log" view on the Profile screen with a
  "copy as text" action, so a log survives being back home wondering what happened on the trail.
- **Optional (not MVP-blocking):** piggyback a batch of recent client-log entries on the next
  successful sync so the worst failures also surface server-side.

## 12. Enums / constrained values

DB-enforced enums (check constraints), not free text. See `data-model.md` for the DDL.

- `locations.type` ∈ `{ peak, trailhead, other }`
- `missions.type` ∈ `{ single, segment }`
- `missions.direction` ∈ `{ null, a_to_b, b_to_a, either }` — reserved, unused in MVP matching.

## 13. GPS / device edge cases

Real device behaviour has more than success/error — each needs its own copy (see `ui-ux.md`
§Tag screen), never collapsed into a generic error:

- **Permission denied** (`GeolocationPositionError.PERMISSION_DENIED`): explain the app needs
  location access; offer a way to re-trigger the prompt or a link to device settings.
- **Timeout / no fix yet** (`TIMEOUT`, common under canopy/overhangs): "still trying to get a GPS
  fix" — the user needs to know whether to wait vs. move.
- **Out of range** (fix acquired, nothing within 100 m): the "no beacon here" state, with
  distance to nearest.
- **Success**: matched, with the device's real `coords.accuracy` shown (a tag at ±300 m near the
  radius boundary is genuinely different information from one at ±5 m).

## 14. Validation & security practice (per `constitution.md` §4)

- Never trust client data: validate that `location_id` exists and is active, that `captured_at`
  is sane (not absurdly future), and that coordinates are in valid lat/long ranges.
- Server independently re-checks the 100 m match on sync (§8).
- All DB access uses parameterised queries / the ORM — never string-built SQL.
- Admin routes gated by a `require_admin` FastAPI dependency asserting `current_user.is_admin`.
- Passwords hashed by FastAPI-Users' defaults; the JWT secret comes from env, never committed.
- Consistent error envelope (`api-contract.md`) so the frontend branches on `code`, not message
  text — requires overriding FastAPI's default exception handlers to emit `{error:{code,message}}`.
