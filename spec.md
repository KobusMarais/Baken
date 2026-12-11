# Baken MVP — Specification (WHAT & WHY)

**Status:** Ready to build.
**Read after:** `constitution.md`. **Read alongside:** every other doc referenced here.

> This document describes *what* Baken MVP does and *why*, in terms a non-technical reader
> can follow. Implementation choices live in `architecture.md`, `data-model.md`,
> `api-contract.md`, and `scoring-engine.md`. Screen detail lives in `ui-ux.md`. Tests live
> in `test-plan.md`.
>
> Requirements are numbered (`FR-n`) so tasks and tests can reference them. User stories
> (`US-n`) carry Given/When/Then acceptance criteria that map 1:1 onto the test scenarios in
> `test-plan.md`. Acceptance scenarios (`AC-n`) are the concrete, checkable outcomes the
> scoring core must satisfy. The traceability matrix in §9 ties all four together.

---

## 1. Summary

Baken is a mobile-first PWA for a local trail-running community around George / the Outeniqua
mountains. Runners tag real locations from a curated list by physically being there. Each week
there is at most one riddle-framed mission. Tagging the right place, and tagging alongside a
friend, earns bonus points. Leaderboards run weekly and all-time. The whole tagging mechanic
works with no cell signal.

The design intent (see `constitution.md` §1) is **fun and low-pressure**: one scored mission
per week, time-capped so it never becomes a grind.

## 2. Personas

- **Runner** (`is_admin = false`): the everyday user. Tags locations, reads the weekly riddle,
  watches the leaderboard, reviews their own tags.
- **Admin** (`is_admin = true`): a runner with extra powers. Sets each week's mission, curates
  the location list, and edits scoring values. Sees the same app as a runner plus an
  admin-only editor. Admin is a permission flag on an ordinary account, not a separate account
  type. The **first** admin is created by the seed script; subsequent admins are granted by an
  existing admin flipping `is_admin` in the database. There is no in-app "become admin" path.

## 3. Functional requirements

### Accounts & roles

- **FR-1** A person can register with display name + email + password and log in. Registration
  **auto-logs the user in** — one call returns both an access token and the user object (no
  separate "verify email then log in" step). Sessions are JWT bearer tokens (30-day lifetime,
  no refresh flow — a deliberate MVP simplification, see `architecture.md` §Auth).
- **FR-2** Every account is a single `users` record with an `is_admin` boolean. Admin powers
  are a permission gate on the same account model — not a separate account type.
- **FR-3** Admin-only actions (mission editing, location curation, scoring config) are rejected
  at the route/dependency level for non-admin users — not merely hidden in the UI.
- **FR-4** Passwords are a **minimum of 8 characters**, enforced both client-side (before
  submit) and server-side. The registration form additionally checks password == confirm.
- **FR-5** A locked-out user can reset their password themselves via a **"Forgot password?"**
  link on Login. They enter their email; if an account exists, an email with a time-limited
  reset link is sent (`RESET_TOKEN_TTL_MIN` = 60 minutes, `README.md` glossary). The response is
  identical whether or not the email is registered, so the endpoint can't be used to enumerate
  accounts. Following the link lets them set a new password (subject to `PASSWORD_MIN_LEN`).
  Email verification at registration remains **out of scope** — added 2026-07-21, overriding the
  earlier "reset is out of scope" call; see `architecture.md` §6 for the mail-provider choice and
  flow, and `constitution.md` §5 for the still-excluded items.

### Locations (curated pool)

- **FR-6** Tagging is limited to a predefined, admin-curated list of locations. Users cannot
  create locations.
- **FR-7** A location has a type of `peak`, `trailhead`, or `other`; a name; canonical
  coordinates; an optional elevation; an optional range (e.g. "Outeniqua"); and an `is_active`
  flag.
- **FR-8** The full **active** location list (including coordinates) is available to the client
  so match-checking can happen on-device with no signal.
- **FR-9** Locations are **soft-deleted only**. Deactivating a location (`is_active = false`)
  removes it from new-tag matching and the public list without breaking any historical
  `tags.location_id` reference. There is no hard-delete.

### Tagging

- **FR-10** Tagging captures the device GPS coordinates and the device local timestamp at the
  moment of the tap. It also captures the device's reported `coords.accuracy` and surfaces it to
  the user.
- **FR-11** A tag "matches" a location if the captured coordinates are within `MATCH_RADIUS_M`
  (**100 m**) of that location's canonical coordinates. This radius is a starting value and is a
  single named constant, not a scattered literal.
- **FR-12** On a match, the runner immediately sees a success message naming the matched
  location and the capture accuracy. On no match, they immediately see an error message with the
  approximate distance to the nearest location, so they can reposition and retry on-site.
- **FR-13** The Tag screen distinguishes **four** GPS outcomes with distinct copy, never one
  generic error: *success* (matched, with accuracy), *out of range* (fix acquired, nothing
  within 100 m), *permission denied*, and *timeout / no fix yet* (common under tree canopy).
  See `ui-ux.md` §Tag screen.
- **FR-14** A tag is stored on the device first (IndexedDB), then uploaded when connectivity
  returns. Loss of signal must never lose a captured tag.
- **FR-15** Each tag carries a **client-generated `client_tag_id`** (UUID) created at capture
  time. Sync is **idempotent** on `(user_id, client_tag_id)`: re-sending a tag returns the
  existing row, never a duplicate.
- **FR-16** Only the **first** matching tag per user, per location, per **week** earns base
  points. Re-tagging the same location the same week may be recorded but earns no extra base
  points and no bonus. This is surfaced to the user as a distinct, non-error state
  (`ALREADY_TAGGED_THIS_WEEK`), not a failure.
- **FR-17** The week a tag belongs to is determined by its `captured_at` (converted to
  `Africa/Johannesburg`), not its upload time. See `scoring-engine.md`.
- **FR-18** The active location list is cached to IndexedDB **immediately after
  login/registration succeeds**, before the Tag button is usable — never lazily on first tag.
  It is refreshed on every app foreground with connectivity.

### Missions & scoring

- **FR-19** Each week has **at most one** mission, set by an admin. A mission is either `single`
  (one target location) or `segment` (two target locations). It carries a title and riddle text;
  the riddle points at the target(s) without naming them.
- **FR-20** The public "current mission" payload **never** includes the target location id(s).
  The riddle answer is never sent to a non-admin client (`constitution.md` §3). Target ids are
  returned **only** on admin-authenticated endpoints.
- **FR-21** Saving a mission is an **upsert keyed on `week_start`** (the Monday of its ISO
  week): saving twice in the same week edits the same row. Admins may set `week_start` to any
  Monday, including future ones, to pre-schedule a mission.
- **FR-22** Any tag of any listed location during the week earns base points (subject to FR-16).
- **FR-23** Tagging the exact single-mission target earns the **riddle bonus** — `base_points ×
  riddle_multiplier` (proposed 10×, admin-configurable).
- **FR-24** On a segment week, tagging **both** designated locations within `SEGMENT_WINDOW_H`
  (**24 h**) of each other (by `captured_at`) earns the **segment bonus** once, on top of the
  base points each tag already earned. Only the mission's designated pair qualifies — arbitrary
  pairs tagged close in time do not.
- **FR-25** Two users who tag the **same location** within `TOGETHER_WINDOW_MIN` (**10 min**) of
  each other (by `captured_at`) each earn the **tagged-together bonus**. The bonus is capped at a
  pair: if 3+ tag together, each still gets exactly the pair bonus (it does not scale up).
- **FR-26** Any bonus (riddle, segment, tagged-together) requires the tag to have synced within
  `SYNC_BONUS_WINDOW_H` (**48 h**) of its `captured_at`. Late tags still earn base points but no
  bonus.
- **FR-27** If no mission is configured for the current week, tagging still works and base
  points still apply; there is simply no bonus available. The app must not error or block
  tagging.
- **FR-28** Extra tagging beyond the mission earns no additional mission points — the weekly cap
  is one scored mission.

### Leaderboards & personal view

- **FR-29** The app shows three leaderboard views: **this week**, **last week**, and
  **all-time** (`range = week | last_week | all_time`). Each shows the top 10 plus the
  requesting user's own rank and score, even if they are outside the top 10. The user's own row
  is always included (it also appears in `top` when they are inside the top 10 — simpler for the
  frontend than conditionally hiding it).
- **FR-30** All leaderboard views are derived from the tag event log joined to mission and
  scoring data — **never** from a stored running total (`constitution.md` §2). Computed live per
  request; no caching/materialisation at MVP scale.
- **FR-31** Leaderboards are eventually consistent: standings may shift as delayed tags sync
  within the 48-hour window. This is surfaced to users so a change doesn't feel arbitrary. After
  48h a result is effectively final.
- **FR-32** A runner can view their own tags on their profile, split into **synced** (confirmed
  server-side) and **pending** (captured locally, not yet uploaded), sorted by capture time
  descending.

### Admin

- **FR-33** An admin can create/edit the current or a future week's mission (title, riddle text,
  type, target location(s)) and preview it via the same home screen runners see.
- **FR-34** An admin can add locations and edit existing ones, including deactivating them
  (`is_active = false`). Deactivated locations remain visible in the admin list (marked
  inactive) and can be reactivated. No delete.
- **FR-35** An admin can change scoring values (base points, riddle multiplier, together bonus,
  segment bonus) by **appending a new `scoring_config` version** with an `effective_from` at or
  after now. Changes apply only to tags captured at/after that timestamp; past weeks are
  unaffected. An `effective_from` in the past is rejected.

### Platform, resilience & observability

- **FR-36** The app is a PWA: installable on a phone, functions fully offline for tagging, and
  syncs when connectivity returns. It is served only over HTTPS (`constitution.md` §3).
- **FR-37** Sync is triggered by app foreground / `visibilitychange` → visible (if online), by
  the `online` event, and by an explicit user-visible "Sync now" action. It must **not** depend
  on the Web Background Sync API (unsupported on iOS Safari); that API may be registered only as
  an optional extra. See `architecture.md` §Sync.
- **FR-38** Every user-triggered mutating action is logged server-side (structured JSON), and
  the client keeps an on-device log (GPS attempts, match results, queue writes, sync attempts,
  uncaught errors) visible in-app via a Debug-log view on the Profile screen. See
  `architecture.md` §Logging.

## 4. User stories (with acceptance criteria)

Each story's criteria map 1:1 onto a scenario in `test-plan.md`. Do not reword them there
without updating this file too. Fixtures (`FX-1/2/3`) are defined in §5.

**US-1 — Register a new standard account.** *As a trail runner, I want to create an account, so
I can tag locations and appear on the leaderboard.*
- Given the registration screen, when I submit a valid display name, email, and matching
  password/confirm (≥ 8 chars), then an account is created with `is_admin = false` and I land on
  the homepage, logged in.
- Given an email that's already registered, when I submit, then I see an inline error and no
  duplicate account is created.
- Given password and confirm don't match, or the password is < 8 chars, when I submit, then I
  see an inline validation error and no account is created.
- There is no "sign up as admin" option anywhere.

**US-2 — Tag a single location alone.** *As a runner, I want to tag a peak by myself, so I earn
points.*
- Given my GPS position is within 100 m of FX-2, when I tap "Tag a location", then I see a
  success message naming Cradock Pass Beacon (with capture accuracy) and a `tags` row is created
  with my `user_id`, `location_id = FX-2`, `captured_at = now`, and the captured lat/lon.
- Given this is my first tag at FX-2 this week, when it's scored, then I'm awarded base points.
- Given FX-2 is the current single-location riddle target and the tag synced within 48 h, when
  scored, then I additionally receive the riddle bonus (`base × riddle_multiplier`).
- Given FX-2 is not the target (or no mission is set), when scored, then I receive base points
  only, and tagging still works normally.

**US-3 — Tag while not close to any location.** *As a runner, I want clear feedback when I'm not
at a tracked location, so I know to reposition.*
- Given my GPS position is the "far" coordinate for every fixture, when I tap "Tag a location",
  then I see an immediate error naming the nearest location and distance, with no `tags` row
  created.
- Given I then move within 100 m of a fixture, when I tap again, then the tag succeeds — the
  error was recoverable.
- This check works with the device fully offline (locations are cached client-side).

**US-4 — Solo segment mission.** *As a runner who ran a full ridge alone, I want credit for both
ends.*
- Given this week's mission is `segment` with targets FX-1 and FX-2, when I tag FX-1 at 09:00 and
  FX-2 at 09:45 (same user), then both tags earn base points and I additionally receive the
  segment bonus once both `captured_at` are within 24 h.
- Given I tag FX-1 at 09:00 but FX-2 36 h later, when evaluated, then no segment bonus — both
  still earn base points.
- Given both tags synced within 48 h of their own `captured_at`, when scoring runs, then the
  segment bonus applies even if retroactive after a delayed sync.

**US-5 — Two runners tag together.** *As two runners side by side, we want credit for tagging
together.*
- Given the FX-1 → FX-2 segment, when User A tags FX-1 at 09:00 and User B tags FX-1 at 09:03
  (within 10 min), then both earn the tagged-together bonus for FX-1 on top of base points.
- Given both go on to tag FX-2 together, when scoring runs, then each earns: base × 2 tags, the
  segment bonus (each on their own tags), and the tagged-together bonus at FX-1 and FX-2.
- Given a third runner C also tags FX-1 in the same 10-min window, when computed, then all three
  each receive the pair bonus, but it does not scale up for the group.
- Given A tags FX-1 and D tags FX-2 at the same timestamp, when evaluated, then no together bonus
  — matching is `location_id` + time window, not just simultaneous timestamps.

**US-6 — Admin edits this week's mission.** *As an admin, I want to set the weekly mission.*
- Given `is_admin = true`, when I open the gear on the homepage, then I reach the Mission Editor
  (unreachable for non-admins).
- Given I fill title, riddle, type = single, one target, when I save, then the week's `missions`
  row is created/updated with `created_by = my id`.
- Given I switch to segment and pick two targets, when I save, then both target ids persist.
- Given I've saved, when I tap "Preview as runner", then I see the same homepage component
  runners see, rendering my riddle text with the answer/target **not** revealed.
- Given I try to reach the editor as a non-admin, when the request is made, then it's rejected at
  the route/dependency level.

**US-7 — Delayed sync still earns the bonus within the window.** *As a runner who tagged offline,
I want my bonus to still apply once I reconnect.*
- Given I tag FX-3 at Monday 08:00 offline and sync Wednesday 06:00 (< 48 h) and FX-3 is the
  riddle target, when it syncs, then the riddle bonus applies retroactively and the leaderboard
  updates.
- Given the same but sync at Thursday 09:00 (> 48 h), when it syncs, then base points only — no
  bonus.

**US-8 — Re-tagging doesn't double-score.** *As the scoring system, I award base once per
user/location/week.*
- Given I already scored a tag at FX-2 this week, when I tag FX-2 again the same week, then it may
  be logged but adds no base points or bonus.
- Given the second tag is in the following week (by `captured_at`), when scored, then it counts as
  a new scoring opportunity.

**US-9 — View leaderboards and personal rank.** *As a runner, I want this-week / last-week /
all-time views.*
- Given tags exist for multiple users this week, when I open "This week", then I see the top 10 by
  total points plus my own rank/score even if outside the top 10.
- Given I switch to "Last week", then it shows the previous week's fixed range, unaffected by the
  current mission.
- Given I switch to "All-time", then it shows cumulative points, no date filter.
- Given a tag is still inside its 48-h window, when a partner tag syncs in and I reload, then my
  score may shift upward — expected eventual consistency, not a bug.

**US-10 — Admin manages the location list.** *As an admin, I want to add and retire locations
without breaking history.*
- Given the Admin → Locations screen, when I submit name/type/lat/lon (+ optional elevation/range),
  then it's created `is_active = true` and appears in `GET /locations` for every client to cache.
- Given a location should no longer be tagged, when I deactivate it, then it drops out of
  `GET /locations` and mission target pickers, but every existing `tags` row and past leaderboard
  is unaffected.
- Given a deactivated location, when I view the admin list, then it's still shown (marked
  inactive) and can be reactivated.
- There is no delete action anywhere.

**US-11 — Admin adds a scoring-config version.** *As an admin, I want to tune points going forward
without rewriting the past.*
- Given the effective config has `base_points = 15`, when I submit a new version with
  `base_points = 20` and `effective_from` next Monday, then a new row is created and the existing
  row is untouched.
- Given a tag scored under the old config, when I reload the leaderboard after saving, then that
  tag's points are unchanged; only tags captured at/after the new `effective_from` use new values.
- Given I submit an `effective_from` in the past, when I save, then it's rejected
  (`INVALID_EFFECTIVE_FROM`).

## 5. Fixtures (shared with `test-plan.md`)

A fixed set of placeholder coordinates so "within range" / "out of range" mean the same thing
everywhere. Each "near" is ~30 m from canonical (inside 100 m); each "far" is ~550 m (outside).
**Replace with surveyed Outeniqua coordinates in the seed script before real-world testing.**

| ID | Name | Type | Canonical lat, lon | "Near" (~30 m, inside) | "Far" (~550 m, outside) |
|---|---|---|---|---|---|
| FX-1 | Saasveld Trailhead | trailhead | -33.9430, 22.5765 | -33.9427, 22.5765 | -33.9380, 22.5765 |
| FX-2 | Cradock Pass Beacon | peak | -33.9560, 22.5100 | -33.9557, 22.5100 | -33.9510, 22.5100 |
| FX-3 | Montagu Pass Lookout | peak | -33.9700, 22.4600 | -33.9703, 22.4600 | -33.9650, 22.4600 |

## 6. Acceptance scenarios (scoring core)

- **AC-1 (FR-11/12, offline):** Airplane mode, GPS on, standing within 100 m of a seeded
  location, tapping tag shows success naming that location. Standing 300 m away shows an error
  with an approximate distance. Neither requires network.
- **AC-2 (FR-16):** A user tags location L twice in the same week. Their weekly base points reflect
  L exactly once.
- **AC-3 (FR-23):** On a single-mission week, a user who tags the target has weekly points equal to
  `base × riddle_multiplier` for that tag (plus base for any other tags).
- **AC-4 (FR-25/26):** User A tags L at 14:00 and syncs immediately; User B tags L at 14:04 and
  syncs 40 h later. Both receive the together bonus, and B's arrival updates the leaderboard
  retroactively. If B instead syncs 50 h later, both get base points only for that tag.
- **AC-5 (FR-24):** Segment week, targets L1 and L2: a user who tags L1 at 09:00 and L2 at 20:00
  the same day earns the segment bonus. A user who tags L1 and a non-target L3 earns no segment
  bonus.
- **AC-6 (FR-27):** In a week with no configured mission, tagging any listed location still awards
  base points and shows success; the home screen indicates there's no active mission rather than
  erroring.
- **AC-7 (FR-29):** A user ranked 14th sees the top 10 and their own row (rank 14) in the same
  view.
- **AC-8 (FR-35):** An admin raises base points effective Wednesday. Tags captured Monday keep
  their original scores; tags captured Thursday use the new value. Re-loading last week's
  leaderboard shows no change.
- **AC-9 (FR-15):** POSTing the same `client_tag_id` twice (a retried sync) yields one row and one
  score, not two.
- **AC-10 (FR-20):** A non-admin calling the current-mission endpoint receives no field from which
  the target location can be determined.

## 7. Screens (MVP)

Eleven routes, mobile-first. Full detail (states, components, copy, accessibility) is in
`ui-ux.md`; the visual reference is `baken-ui-mockup.html`.

1. **Welcome** — app intro; entry to Login / Register.
2. **Login** — email + password. "Forgot password?" links to the reset flow (FR-5).
2a. **Forgot password** — email entry, requests a reset link (FR-5).
2b. **Reset password** — new password + confirm, reached via the emailed link (FR-5).
3. **Register** — display name, email, password + confirm; auto-login on success.
4. **Home** — this week's mission (riddle + type, no answer), quick stats, tag CTA; admin gear
   visible only to admins.
5. **Tag** — GPS status + accuracy, one large tag button, immediate success/error feedback for all
   four GPS states, sync-state indicator.
6. **Leaderboard** — this-week / last-week / all-time toggle; top 10 + own row.
7. **Profile** — display name, headline stats, synced tags list, pending-sync tags list, and the
   Debug-log view.
8. **Admin config** (admin only) — Mission Editor, Location Manager, Scoring Config; "preview as
   runner" returns to Home.

## 8. Scope

**In scope (MVP):** predefined location list (peaks/trailheads/other), offline-first tagging with
idempotent sync, weekly riddle mission (single or segment), base + riddle bonus, tagged-together
bonus, segment bonus, weekly + all-time leaderboards, admin/user roles, admin management of
missions/locations/scoring, PWA install + offline, structured server + client logging,
email-based password reset (FR-5, added 2026-07-21).

**Out of scope (MVP):** everything in `constitution.md` §5 — profiles beyond the bare tag list,
social features, permission tiers beyond `is_admin`, achievements, persistent lore, anti-cheat,
email verification at registration, rate limiting, desktop layouts.

## 9. Traceability matrix

| Requirement area | FRs | User stories | Acceptance | Tests (`test-plan.md`) |
|---|---|---|---|---|
| Register / login / roles | FR-1–5, FR-33(guard) | US-1, US-6(guard) | AC-10(guard) | E2E-1, unit #8, #9 |
| Location pool & caching | FR-6–9, FR-18 | US-2, US-3, US-10 | AC-1 | E2E-2, E2E-3, unit #1, #11 |
| Tagging & idempotency | FR-10–17 | US-2, US-3, US-8 | AC-1, AC-2, AC-9 | E2E-2, E2E-3, API-8, unit #1, #7, #10 |
| Missions & answer-hiding | FR-19–21, FR-33 | US-6 | AC-10 | E2E-6, unit (guard) |
| Riddle bonus | FR-23, FR-26 | US-2, US-7 | AC-3 | E2E-2, API-7, unit #3, #4 |
| Segment bonus | FR-24, FR-26 | US-4 | AC-5 | E2E-4, unit #6 |
| Tagged-together bonus | FR-25, FR-26 | US-5 | AC-4 | E2E-5, unit #5 |
| Weekly cap / week logic | FR-16, FR-17, FR-28 | US-8 | AC-2 | API-8, unit #2, #7 |
| Leaderboards | FR-29–31 | US-9 | AC-7 | E2E-9 |
| Personal tag list | FR-32 | US-9 | — | E2E-9 (profile) |
| Scoring-config versioning | FR-35 | US-11 | AC-8 | API-11, unit #3 |
| Location management | FR-9, FR-34 | US-10 | — | E2E-10, unit #11 |
| Platform / offline / logging | FR-36–38 | US-7 | AC-1 | E2E-2/3 (offline), manual gate |

## 10. Open questions — resolved 2026-07-21

Everything technical is resolved elsewhere in this set. These were genuine preference/logistics
calls; decisions below:

- **Final hosting account/platform** — deferred. Not decided until the localhost build is
  working end-to-end; not needed for any phase in `build-plan.md` before the deploy phase. A
  concrete recommendation (Render or Railway) remains in `architecture.md` for when the time
  comes.
- **`ADMIN_EMAIL` / `ADMIN_PASSWORD`** — set. Values live in `local-secrets.md` (outside this
  spec folder, gitignored, never committed) and get wired into `.env` at seed time
  (`architecture.md` §7).
- **Seed coordinates** — placeholders in `data-model.md` stand for now; will be corrected with
  real surveyed coordinates during on-device field testing.
- **Point values** — proposed starting values in `data-model.md` §Seed stand for now; adjust
  later via the admin `scoring_config` UI if testing shows they're off.
- **Weekly riddles** — written by the admin, who also decides whether difficulty scales across
  a season. Ops process, not a system requirement — no spec change needed.
- **Out-of-MVP scope stays out.** MVP must be fully complete, end to end, before any additional
  feature — including anything on `constitution.md` §5's excluded list — is considered.
