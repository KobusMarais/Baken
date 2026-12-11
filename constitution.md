# Baken — Constitution

> The non-negotiable principles for this project. Every other document in `BakenBeforeAI/`
> — `spec.md`, `architecture.md`, `data-model.md`, `api-contract.md`, `scoring-engine.md`,
> `ui-ux.md`, `test-plan.md`, `build-plan.md` — must stay consistent with this file. When a
> later decision conflicts with a principle here, **this file wins** unless it is explicitly
> amended (see §6).
>
> This is the guardrail an implementing agent checks its own work against. If a build
> decision would violate one of these, that decision is wrong — not the constitution.

---

## 0. What Baken is (one paragraph)

Baken is a **mobile-first Progressive Web App** for a local trail-running community around
George and the Outeniqua mountains. Runners "tag" real locations (peaks, trailheads, notable
points) from a curated list by physically being there. Each week there is at most one
riddle-framed mission. Tagging the right place — and tagging alongside a friend — earns bonus
points. Leaderboards run weekly and all-time. The core tagging mechanic must work with **no
cell signal**. The design intent is **fun and low-pressure**: one scored mission per week,
time-capped so it never becomes a grind. ("Baken" is Afrikaans for *beacon*, a nod to the
trig beacons on South African summits.)

---

## 1. Product principles

**Time-capped, not effort-maximizing.** One scored mission per week. More time in the
mountains does not equal more points. This prevents the game from becoming "whoever has the
most free time wins." Any feature that would reward raw volume of activity is out of bounds.

**Story over pure randomness.** Missions are framed as a weekly riddle/clue, not "random
location, go tag it." The narrative stays as light per-mission flavour text (local history, a
mountain's shape or story) — **not** a persistent lore system, factions, or unlocking
chapters. A deeper narrative layer is explicitly a V2 idea, not an MVP prerequisite.

**Community-first.** Tagging together is explicitly rewarded. Solo tagging still counts, but
pairs score more. The social angle is a first-class mechanic, not a bolt-on.

**Resilient to no-signal conditions.** The core mechanic (capturing a tag) must work in the
mountains where cell signal is unreliable or absent. What is lost without signal is
*upload/sync*, **never** the ability to capture an accurate, scoreable tag.

---

## 2. Scoring-integrity principles (load-bearing — never trade away)

These exist for real correctness reasons (retroactive scoring, avoiding drift), not as
architectural flourish. They may not be traded away for convenience.

**Tags are an immutable event log.** A tag records what happened (location, user, captured
timestamp, coordinates). Points are **never** stored as a running total on the user — they
are always a *derived calculation* over the event log. This lets retroactive matches be
recalculated cleanly without patching historical scores. The `tags` table is append-only:
never updated in place, never deleted.

**Scoring config is versioned, never mutated in place.** Point values are admin-editable but
stored as **append-only versions** with an `effective_from` timestamp. A tag is always scored
using whichever config version was active at that tag's `captured_at`. Changing a value today
must never silently rewrite last week's scores. A `scoring_config` row is never `UPDATE`d
after it has scored a tag — a new version is inserted instead.

**Bonus eligibility has a hard 48-hour cutoff.** A tag must sync within **48 hours** of its
`captured_at` to be eligible for *any* bonus (riddle, segment, tagged-together). After 48h it
still earns base points, but no bonus is applied retroactively. This bounds how far the
leaderboard can shift and gives a predictable "is this result final yet" answer.

**Week membership is decided by `captured_at`, not sync time.** A tag counts toward the week
it was actually taken in, regardless of when it uploads.

---

## 3. Correctness invariants that are now non-negotiable

These were latent assumptions in earlier drafts. A senior-engineer pass made them explicit
because an implementation that misses any one of them **looks correct but ships broken** — on
a real phone, on a real trail, or as a real security hole. They are constitution-level now.

**HTTPS everywhere the app is reachable from a phone — no exceptions but `localhost`.**
`navigator.geolocation` and service-worker registration are both blocked by browsers on
insecure origins. A LAN IP (`http://192.168.x.x`) is **not** a secure context. Shipping — or
even device-testing — without HTTPS means the app's two core mechanics (GPS capture, offline
support) silently do nothing. See `architecture.md` §Deployment.

**The mission answer is never sent to a non-admin client.** `missions.target_location_id` and
`target_location_id_2` are the answer to the week's riddle. No non-admin API response may ever
include them. Riddle-target matching happens **server-side only**. (Location *proximity*
matching against the public location list is fine client-side — that list is meant to be
public. The two must never be conflated.) See `architecture.md` §Security and `api-contract.md`.

**Tag sync is idempotent.** Every tag carries a client-generated `client_tag_id`. The sync
endpoint is idempotent on `(user_id, client_tag_id)`: re-sending a tag after a dropped
response returns the existing row, never a duplicate. A duplicate tag corrupts the append-only
log the entire scoring model depends on. See `data-model.md` and `api-contract.md`.

**Week boundaries are `Africa/Johannesburg`, Monday 00:00 local — never UTC.** Every scoring
rule (one tag per week, which week a tag belongs to, when the leaderboard resets) depends on
this. Store timestamps as UTC; convert to local time before deciding which week a timestamp
falls in. See `scoring-engine.md`.

**Locations are soft-deleted, never hard-deleted.** A location that has been tagged must exist
forever so historical `tags.location_id` foreign keys and past leaderboards stay valid.
"Removing" a location sets `is_active = false`. There is intentionally no `DELETE` path.

**Every magic number is a single named constant.** The match radius (100 m), the
tagged-together window (10 min), the segment window (24 h), the sync/bonus window (48 h), the
clock-drift tolerance (2 min), the token lifetime (30 days) and the password minimum (8) are
each defined **once** and referenced everywhere. No scattered literals. See the glossary in
`README.md` §Named constants.

---

## 4. Build philosophy

**Optimise for readability over cleverness.** Code should be understandable by a keen high
school or first-year CS student: clear names, straightforward control flow, comments that
explain *why* when the reasoning isn't obvious. The goal is code you can read start to finish
and actually understand — not code that merely *looks* simple by hiding complexity.

**Avoid premature abstraction.** No generic base classes, repository/service-layer
indirection, or plugin architecture "in case we need it later." Write the direct, obvious
version first; add abstraction only when a second concrete use case actually demands it. This
is a small MVP for a local community, not an enterprise system.

**Still follow real good practice.** The above is not a licence for sloppiness. Always:
validate input, never trust client data, use parameterised queries (never string-built SQL),
return meaningful errors, and keep functions small and single-purpose. The event-log,
versioned-config, idempotency, and answer-hiding patterns are mandatory.

**Prefer boring, well-documented libraries and patterns** over novel ones — so it stays easy
to look something up, ask for an explanation later, or find a tutorial when stuck. The exact
stack is pinned in `architecture.md` specifically so a build agent can't pick a
different-but-equally-reasonable option on a different day and create an inconsistent codebase.

**One new thing at a time.** The backend (Python/FastAPI) is deliberately the learning
surface; the frontend stays on already-comfortable ground (Vue). Don't introduce additional
unfamiliar tech into the MVP.

**Tests for the risky core, not for everything.** Full coverage is not a goal at this size.
The scoring/bonus/time-window logic — the code that reads correctly but hides off-by-one and
edge bugs — gets real, targeted tests written **in the same change as the function**. See
`test-plan.md`.

**Observability from day one.** Structured server logs and an on-device client log are
required, not polish. A large share of this app's failure surface (GPS permission, timeout,
IndexedDB, sync) happens entirely on the phone, often offline, and never reaches the server.
See `architecture.md` §Logging.

---

## 5. Scope discipline

The MVP is the **core loop end to end**, kept lean. The following are **out of scope for
MVP** and must not creep in without an explicit decision:

- User profiles (bios, stats, badges, public view). The MVP profile is a bare personal tag
  list plus a debug-log view.
- Social features: photos, comments, shared route logs.
- Permission tiers beyond a single `is_admin` boolean.
- Achievements (per-location "first tag," completionist).
- Persistent narrative/lore system across missions.
- Anti-cheat / GPS-spoofing defence — MVP is tested by a small trusted group. (V2: moderator
  review and/or Strava cross-checking.)
- Email verification at registration — accounts are usable immediately on signup, unverified.
  (Password reset moved **into** MVP scope on 2026-07-21 — see `spec.md` FR-5 and
  `architecture.md` §6 — because it was needed sooner than expected; it's no longer on this
  excluded list.)
- Rate limiting / API abuse prevention — consistent with the anti-cheat stance above.
- Desktop-optimised layouts. The app is **mobile-first, mobile-only** in practice; build for
  phone screens from the start, not as a responsive afterthought.

Anything not listed inside MVP scope in `spec.md` §Scope is out. Everything *inside* that
boundary must be fully specified before build — that is the whole point of this doc set.

---

## 6. Amendment

Changing a principle here is a deliberate act, not an implementation detail. If a build
decision requires breaking one of these, **update this file first** — note what changed and
why — then propagate the change to the affected documents. An agent that finds itself wanting
to violate a principle should stop and surface the conflict, not quietly route around it.
