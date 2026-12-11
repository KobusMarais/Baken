# Baken MVP — API Contract

**Read after:** `data-model.md`. **Owns:** the REST surface between the Vue PWA and the FastAPI
backend. Field names and shapes here are **binding** — the frontend and backend must agree with
this file exactly. FastAPI auto-generates OpenAPI docs at `/docs`; those generated docs should
match this file, and this file is the human-readable source of truth.

> All timestamps are ISO 8601 UTC on the wire (e.g. `2026-07-21T14:03:00Z`). Local-week
> bucketing happens server-side (`architecture.md` §4). All bodies are JSON.

---

## Conventions

- **Base path:** `/api/v1`.
- **Auth:** `Authorization: Bearer <jwt>` on every request except `POST /auth/register` and
  `POST /auth/login`. Endpoints marked 🔒 require a valid token; 👑 additionally require
  `is_admin = true`.
- **IDs:** `location_id` is an **integer**; `tag.id`, `client_tag_id`, `mission.id`, `user.id`,
  `scoring_config.id` are **UUID strings**.
- **Error envelope — every non-2xx response body:**
  ```json
  { "error": { "code": "SNAKE_CASE_CODE", "message": "Human-readable explanation." } }
  ```
  The frontend branches on `code`, never on message text. (This requires overriding FastAPI's
  default `{"detail": ...}` handlers — see `architecture.md` §14.)
- **Lists** return a bare JSON array unless otherwise noted. Nothing in MVP scope needs
  pagination given the community size, except `GET /tags/me` which offers optional simple
  pagination.

---

## Auth

### `POST /api/v1/auth/register`
Create an account **and log in** (one response, per `architecture.md` §6).

**Request**
```json
{ "display_name": "Kobus Marais", "email": "k.marais42@gmail.com", "password": "correct horse battery" }
```
**201**
```json
{ "access_token": "<jwt>",
  "user": { "id": "uuid", "display_name": "Kobus Marais", "email": "k.marais42@gmail.com", "is_admin": false } }
```
**Errors:** `400 VALIDATION_ERROR` (password < 8 chars, missing/blank field),
`409 EMAIL_ALREADY_REGISTERED`. Registration only ever creates `is_admin = false` accounts.

### `POST /api/v1/auth/login`
**Request:** `{ "email": "...", "password": "..." }`
**200:** same shape as register's success response.
**Errors:** `401 INVALID_CREDENTIALS`.

### `POST /api/v1/auth/forgot-password`
Added 2026-07-21 (FR-5, `architecture.md` §6). Request a password reset email.

**Request**
```json
{ "email": "k.marais42@gmail.com" }
```
**200** — always, whether or not the email is registered (no account enumeration):
```json
{ "message": "If that email is registered, a reset link has been sent." }
```

### `POST /api/v1/auth/reset-password`
Added 2026-07-21 (FR-5). Consume the token from the emailed link and set a new password.

**Request**
```json
{ "token": "<jwt from email link>", "password": "correct horse battery" }
```
**200:** `{ "message": "Password updated." }`
**Errors:** `400 VALIDATION_ERROR` (password < 8 chars), `400 INVALID_OR_EXPIRED_TOKEN`.

### `GET /api/v1/users/me` 🔒
**200**
```json
{ "id": "uuid", "email": "k.marais42@gmail.com", "display_name": "Kobus Marais",
  "is_admin": false, "created_at": "2026-07-01T08:00:00Z" }
```

---

## Locations

### `GET /api/v1/locations` 🔒
The full **active** curated list — the payload the client caches to IndexedDB for offline
matching (FR-8). Inactive locations are excluded here (see the admin variant to see all).

**200**
```json
[
  { "id": 2, "name": "Cradock Pass Beacon", "type": "peak",
    "latitude": -33.9560, "longitude": 22.5100, "elevation": 1010, "range": "Outeniqua" }
]
```

---

## Missions

### `GET /api/v1/missions/current` 🔒
The homepage's mission card for the current local week. **Never includes `target_location_id`
or `target_location_id_2`** — the riddle answer is not sent to non-admins (`constitution.md` §3,
`architecture.md` §5).

**200 (mission set)**
```json
{ "id": "uuid", "week_start": "2026-07-20", "type": "segment",
  "title": "The Ridge that Watches Over George",
  "riddle_text": "Start where the fynbos gives way to gravel...",
  "ends_at": "2026-07-26T21:59:59Z" }
```
**200 (no mission):** body is `null` — **not** a 404. Tagging still works normally (FR-27); the
frontend shows a "no active mission" state.

---

## Tags

### `POST /api/v1/tags/sync` 🔒
**Idempotent batch** upload of the client's offline queue. The client sends every pending tag;
re-sending is always safe. Idempotency is per item on `(user_id, client_tag_id)`
(`architecture.md` §8). A per-item failure never fails the whole batch.

**Request**
```json
{
  "tags": [
    { "client_tag_id": "c0ffee00-0000-4000-8000-000000000001",
      "location_id": 2,
      "captured_at": "2026-07-21T07:14:00Z",
      "latitude": -33.9557, "longitude": 22.5100, "accuracy_m": 6.0 }
  ]
}
```

**Per-item server behaviour**
- Upsert on `(user_id, client_tag_id)`. A new pair → insert (`status: "created"`); an existing
  pair → no-op returning the stored row (`status: "duplicate"`); its `synced_at` does **not**
  move.
- Server sets `synced_at = now()` on **first** insert only.
- Validation (per item, on first insert): `location_id` exists **and** is active (else
  `LOCATION_NOT_FOUND`); `captured_at` not more than a few minutes in the future (else
  `VALIDATION_ERROR`); coordinates in range; server re-checks the 100 m match against the claimed
  location (else `NO_LOCATION_MATCH`). A failed item is returned with `status: "rejected"` and an
  `error` object.
- The `scored` / `base_points` / `bonus_*` fields reflect the tag's contribution **as computable
  at sync time**. Bonuses that only complete when a *different* tag syncs in later (a partner's
  together-tag, the second half of a segment) surface through the leaderboard and `GET /tags/me`,
  not by mutating this response. The leaderboard is always the source of truth for points (FR-30).

**200** (batch always returns 200; read per-item `status`)
```json
{
  "results": [
    { "client_tag_id": "c0ffee00-0000-4000-8000-000000000001",
      "status": "created",
      "id": "uuid",
      "location": { "id": 2, "name": "Cradock Pass Beacon" },
      "captured_at": "2026-07-21T07:14:00Z",
      "synced_at": "2026-07-21T09:02:11Z",
      "scored": true, "base_points": 15, "bonus_points": 0, "bonus_type": null, "note": null,
      "error": null }
  ]
}
```
- `status` ∈ `created | duplicate | rejected`. `bonus_type` ∈ `null | riddle | segment |
  tagged_together`.
- **Not-an-error case:** `scored: false, note: "ALREADY_TAGGED_THIS_WEEK"` when the
  one-tag-per-location-per-week cap applies (FR-16). Still `status: created` (the tag is logged),
  still HTTP 200 — the frontend shows it distinctly from a fresh scoring tag, not as a failure.
- **Client action:** remove `created` + `duplicate` items from the local `pending_tags` queue;
  keep `rejected` items for the Debug log / retry.

### `GET /api/v1/tags/me` 🔒
The current user's **synced** tags (pending tags live only in the client's IndexedDB queue until
they land here, FR-32). Sorted by `captured_at` descending.

**Query params:** optional `?limit=50&before=<captured_at>` for simple pagination.

**200**
```json
[
  { "id": "uuid", "location": { "id": 1, "name": "Saasveld Trailhead" },
    "captured_at": "2026-07-21T08:02:00Z",
    "base_points": 15, "bonus_points": 0, "bonus_type": null, "synced_at": "2026-07-21T09:02:00Z" }
]
```
> Points are the derived value for that tag under the config active at its `captured_at`.

---

## Leaderboard

### `GET /api/v1/leaderboard?range=week|last_week|all_time` 🔒
Top 10 plus the requesting user's own row (FR-29). Computed live from the event log (FR-30); no
caching at MVP scale. `week` → current local ISO week; `last_week` → previous; `all_time` →
unfiltered.

**200**
```json
{
  "range": "week",
  "week_start": "2026-07-20",
  "top": [
    { "rank": 1, "user_id": "uuid", "display_name": "Riaan Steyn", "points": 410 },
    { "rank": 2, "user_id": "uuid", "display_name": "Marizanne Els", "points": 365 }
  ],
  "me": { "rank": 14, "user_id": "uuid", "display_name": "Kobus Marais", "points": 30 },
  "eventually_consistent": true
}
```
- `top` is capped at 10. `me` is **always** included, even when inside the top 10 (in which case
  it also appears in `top`) — simpler for the frontend than conditionally hiding a "your rank"
  row.
- `eventually_consistent` is a UI hint ("scores may update as tags sync", FR-31). For `all_time`,
  `week_start` is `null`.

---

## Admin (all 👑; `403 NOT_ADMIN` otherwise)

Target location ids are returned **only** under `/admin` (`constitution.md` §3).

### `GET /api/v1/admin/missions?week_start=2026-07-20` 👑
Full row including target(s) — the one place they're ever returned.
**200**
```json
{ "id": "uuid", "week_start": "2026-07-20", "type": "segment", "title": "...", "riddle_text": "...",
  "target_location_id": 1, "target_location_id_2": 2, "direction": null }
```
**404 MISSION_NOT_FOUND** if that week has no mission (the frontend treats this as "show an empty
editor," not an error state).

### `PUT /api/v1/admin/missions` 👑
Upsert keyed on `week_start` (FR-21). Body matches the `GET` shape minus `id`.
**Validation:** `week_start` must be a Monday; `type ∈ {single, segment}`; if `single`,
`target_location_id_2` must be null; if `segment`, it must be present, exist, and differ from
`target_location_id`; both target ids must reference active locations.
**200** with the saved row. **400 VALIDATION_ERROR** on any rule above.

### `GET /api/v1/admin/locations` 👑
All locations, **including** `is_active = false` ones (so admins can see/reactivate them).
**200:** array, same shape as public `GET /locations` plus `is_active`.

### `POST /api/v1/admin/locations` 👑
Create a location. **Request:** `{ name, type, latitude, longitude, elevation?, range? }`.
**Validation:** `name` non-empty; `type ∈ {peak, trailhead, other}`; `latitude ∈ [-90, 90]`;
`longitude ∈ [-180, 180]`; `elevation` optional integer; `range` optional.
**201** with the created row (`is_active: true`).

### `PATCH /api/v1/admin/locations/{id}` 👑
Partial update of any subset of the same fields — primarily to set `is_active: false`
(soft-delete) or fix a typo/coordinate. **200** with the updated row. **404 LOCATION_NOT_FOUND**
if missing. There is **no** `DELETE /admin/locations/{id}` — by design.

### `GET /api/v1/admin/scoring-config` 👑
All versions, most recent `effective_from` first.
**200:** array of `{ id, base_points, riddle_multiplier, together_bonus, segment_bonus, effective_from, created_by }`.

### `POST /api/v1/admin/scoring-config` 👑
Append a **new version** — never edits an existing row (`constitution.md` §2).
**Request:** `{ base_points, riddle_multiplier, together_bonus, segment_bonus, effective_from }`.
**Validation:** all point values `>= 0`; `riddle_multiplier >= 1`; `effective_from` must be now
or in the future (a past value would change how already-scored tags display) → else
`400 INVALID_EFFECTIVE_FROM`. **201** with the created row.

---

## Error codes reference

| Code | Status | Meaning |
|---|---|---|
| `VALIDATION_ERROR` | 400 | Malformed / missing / out-of-range request fields (incl. password < 8). |
| `INVALID_EFFECTIVE_FROM` | 400 | Scoring-config `effective_from` is in the past. |
| `INVALID_CREDENTIALS` | 401 | Login email/password didn't match. |
| `UNAUTHENTICATED` | 401 | Missing / expired / invalid bearer token. |
| `NOT_ADMIN` | 403 | Valid user, but `is_admin = false` on an admin-only route. |
| `LOCATION_NOT_FOUND` | 404 | `location_id` doesn't exist or is inactive. |
| `MISSION_NOT_FOUND` | 404 | No mission row for the requested `week_start`. |
| `EMAIL_ALREADY_REGISTERED` | 409 | Duplicate registration attempt. |
| `INVALID_OR_EXPIRED_TOKEN` | 400 | Reset-password token is malformed, expired (> `RESET_TOKEN_TTL_MIN`), or already used (password changed since it was issued). |
| `NO_LOCATION_MATCH` | 422 | Submitted coordinates don't match any active location within 100 m (should be caught client-side first). |

> `NO_LOCATION_MATCH` and `LOCATION_NOT_FOUND` appear **per item** inside a `tags/sync` response's
> `rejected` items, not as a top-level batch error — the batch itself returns 200.

---

## Endpoint summary

| Method | Path | Auth |
|---|---|---|
| POST | `/api/v1/auth/register` | — |
| POST | `/api/v1/auth/login` | — |
| POST | `/api/v1/auth/forgot-password` | — |
| POST | `/api/v1/auth/reset-password` | — |
| GET | `/api/v1/users/me` | 🔒 |
| GET | `/api/v1/locations` | 🔒 |
| GET | `/api/v1/missions/current` | 🔒 |
| POST | `/api/v1/tags/sync` | 🔒 |
| GET | `/api/v1/tags/me` | 🔒 |
| GET | `/api/v1/leaderboard` | 🔒 |
| GET | `/api/v1/admin/missions` | 👑 |
| PUT | `/api/v1/admin/missions` | 👑 |
| GET | `/api/v1/admin/locations` | 👑 |
| POST | `/api/v1/admin/locations` | 👑 |
| PATCH | `/api/v1/admin/locations/{id}` | 👑 |
| GET | `/api/v1/admin/scoring-config` | 👑 |
| POST | `/api/v1/admin/scoring-config` | 👑 |
