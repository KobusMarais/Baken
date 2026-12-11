# Baken — Consolidated Specification (`BakenBeforeAI`)

This is the **single, authoritative, build-ready specification** for Baken, consolidated from the
two earlier document sets — `baken-spec/` (the spec-kit–style set) and `Bakenv2/` (the
gap-analysis + technical-decisions set). Those two drifted apart because they were written in
separate sessions against separate directories; this set merges them, resolves every place they
disagreed, and hardens the result specifically so an **AI agent can implement it from scratch and
ship the first run without needing modifications.**

The name is literal: this is Baken *before AI* — the finalized human-authored intent, frozen and
made internally consistent, that the implementing agent reads before writing any code. The two
original folders remain untouched as history; **this folder supersedes both.**

> **Running the app locally?** See [`DEVELOPMENT.md`](DEVELOPMENT.md) (backend, frontend,
> git hooks, database). Code lives in [`backend/`](backend/) and [`frontend/`](frontend/).

## What's here

```
BakenBeforeAI/
├─ README.md            ← you are here: reading order, the source-of-truth rule,
│                          the named-constants glossary, and the consolidation log
├─ constitution.md      ← non-negotiable principles (WHY it's built this way) — read first
├─ spec.md              ← WHAT & WHY: FR-n requirements, US-n stories, AC-n acceptance, traceability
├─ architecture.md      ← HOW: stack pins, repo layout, every resolved ambiguity, deploy, logging
├─ data-model.md        ← schema: Mermaid ERD + migration-ready Postgres DDL + seed shape
├─ api-contract.md      ← REST surface: endpoints, JSON shapes, error envelope, status codes
├─ scoring-engine.md    ← the tested core: pure functions, boundary rules, worked examples
├─ ui-ux.md             ← full UI/UX: design tokens, every screen, every state, copy, accessibility
├─ test-plan.md         ← unit (write-with-function, pre-push) + E2E (after the gate) + fixtures
├─ build-plan.md        ← phased build order with checkpoints, then two-stage deploy
└─ baken-ui-mockup.html ← visual reference (open in a browser; demo-only controls are marked)
```

## Reading order (do this before writing any code)

1. **`constitution.md`** — the rules everything else obeys.
2. **`spec.md`** — numbered requirements and acceptance criteria.
3. **`architecture.md`** — the stack and every "the spec doesn't say" resolved.
4. **`data-model.md`** — the schema.
5. **`api-contract.md`** — the endpoints to build against.
6. **`scoring-engine.md`** — the risky, tested core.
7. **`ui-ux.md`** — screens and states (+ open `baken-ui-mockup.html`).
8. **`test-plan.md`** — what to test and when.
9. **`build-plan.md`** — the sequence to actually build it.

## The one rule that keeps this set consistent

**One source of truth per fact.** Each fact lives in exactly one document; everything else
*points* at it rather than restating it. If you change a fact, change it in its owning document
and the pointers stay valid. This is the discipline whose absence produced the two divergent
sets in the first place. Owners:

| Fact | Owner |
|---|---|
| Principles / guardrails | `constitution.md` |
| Requirements, stories, acceptance, scope | `spec.md` |
| Stack, conventions, timezone, auth, deploy, logging | `architecture.md` |
| Tables, columns, constraints, indexes, seed | `data-model.md` |
| Endpoints, request/response shapes, error codes | `api-contract.md` |
| Scoring math, boundaries, function signatures | `scoring-engine.md` |
| Screens, states, components, copy, a11y | `ui-ux.md` |
| Named constants | **this file, below** |

## Named constants (the canonical glossary)

Every magic number lives here **once** and is referenced by name everywhere else
(`constitution.md` §3). Define these as real named constants in code (backend and, where shared,
frontend) — never scattered literals.

| Constant | Value | Meaning | Referenced by |
|---|---|---|---|
| `MATCH_RADIUS_M` | `100` metres | A tag matches a location within this radius (inclusive). | `scoring-engine.md`, `ui-ux.md`, `spec.md` FR-11 |
| `TOGETHER_WINDOW_MIN` | `10` minutes | Two users' tags at one location count as "together" within this window. | `scoring-engine.md`, `spec.md` FR-25 |
| `SEGMENT_WINDOW_H` | `24` hours | Both segment targets must be tagged within this window. | `scoring-engine.md`, `spec.md` FR-24 |
| `SYNC_BONUS_WINDOW_H` | `48` hours | A tag must sync within this of `captured_at` to earn any bonus. | `constitution.md` §2, `scoring-engine.md`, `spec.md` FR-26 |
| `CLOCK_DRIFT_TOLERANCE_MIN` | `2` minutes | Added on top of **every** time window to absorb device-clock drift. | `scoring-engine.md`, `architecture.md` §4 |
| `WEEK_TZ` | `Africa/Johannesburg` | Timezone for all week-boundary math (Monday 00:00 local). | `architecture.md` §4, `scoring-engine.md` |
| `PASSWORD_MIN_LEN` | `8` characters | Minimum password length (client + server). | `spec.md` FR-4, `api-contract.md` |
| `TOKEN_TTL_DAYS` | `30` days | JWT lifetime; no refresh flow (MVP simplification). | `architecture.md` §6 |
| `RESET_TOKEN_TTL_MIN` | `60` minutes | Password-reset link lifetime (added 2026-07-21). | `architecture.md` §6, `spec.md` FR-5, `api-contract.md` |

Proposed starting **point values** (base 15, riddle ×10.00, together 20, segment 120) are **not**
constants — they live in the `scoring_config` table and are admin-tunable (`data-model.md` §6).

## Using it with a coding agent

1. Point the agent at this folder; have it read the files in the order above.
2. Have it work `build-plan.md` phase by phase, writing unit tests in the same change as each
   function (`test-plan.md`) and hitting each phase's checkpoint before moving on.
3. Keep `constitution.md` as the guardrail: if the agent proposes a stored score total, an
   in-place `scoring_config` edit, a leaked mission target, a hard-deleted location, a UTC week
   boundary, or a Background-Sync-only sync strategy — that's a violation, reject it.
4. The scoring engine (`scoring-engine.md`, Phase 5) is the critical, tested core. Build and test
   it before the leaderboard and tag sync depend on it.

---

## Appendix — Consolidation log (what was reconciled, and why)

The two source sets agreed on the product and most mechanics. Where they diverged, a
senior-engineer pass picked the stronger option and made it consistent across every document.
The resolutions below are already baked into the docs; this log exists so the decisions are
auditable rather than silent.

| # | Topic | `baken-spec` had | `Bakenv2` had | **Resolution & why** |
|---|---|---|---|---|
| 1 | **Location ID type** | `INTEGER` identity | `uuid` | **INTEGER** — a small, curated, admin-managed list stays readable in seed data, admin UI, and mission target selectors. Every *other* PK stays UUID. |
| 2 | **Tag identity / idempotency** | `tags.id` = client UUID (PK) | server `id` + separate `client_tag_id`, unique per `(user_id, client_tag_id)` | **Bakenv2's** — never trust a client-supplied primary key; avoids cross-user collision; server PK independent. |
| 3 | **Tag sync endpoint** | batch `POST /tags/sync` | single idempotent `POST /tags` | **Batch `POST /tags/sync`, idempotent per item** — matches the real "flush the offline queue" use case *and* keeps per-item idempotency + rich scoring results. Best of both. |
| 4 | **API base path** | `/api` | `/api/v1` | **`/api/v1`** — versioned, trivial, future-proof. |
| 5 | **Auth response** | raw FastAPI-Users routes (form login, register→user) | `{access_token, user}` from register (auto-login), JSON login | **Bakenv2's** — one-call auto-login matches the mockup and is better UX; wrapper detail documented. |
| 6 | **Error envelope** | FastAPI default `{detail}` | `{error:{code,message}}` | **Coded envelope** — the frontend branches on `code`, not message text. Requires overriding FastAPI handlers (noted). |
| 7 | **Admin routing** | same paths gated by role | `/admin/*` prefix | **`/admin/*` prefix** — cleaner separation and makes "target ids only here" easy to enforce and grep. |
| 8 | **`riddle_multiplier` type** | `NUMERIC(5,2)` (≥1) | `int` | **`NUMERIC(5,2)`** — allows fractional multipliers; rounding rule pinned (`ROUND_HALF_UP`). |
| 9 | **Timezone / week** | unstated (loose ISO week) | `Africa/Johannesburg`, Mon 00:00 local | **Bakenv2's** — load-bearing for all scoring; `baken-spec` left it dangerously open. |
| 10 | **Clock-drift tolerance** | "windows are wide enough," no number | `±2 min` named constant on top of windows | **±2 min constant** — an unspecified tolerance isn't implementable; applied to all three windows. |
| 11 | **Location soft-delete** | none | `is_active` | **`is_active`, never hard-delete** — a hard delete breaks historical `tags` FKs and past leaderboards. |
| 12 | **Mission save / scheduling** | `POST` + `PATCH`, 409 if exists | `PUT` upsert on `week_start`, pre-schedule future weeks | **Upsert on `week_start` + pre-scheduling** — simpler and more useful. |
| 13 | **Leaderboard range param** | `week\|last\|all` | `week\|last_week\|all_time` | **`week\|last_week\|all_time`** — explicit and self-describing. |
| 14 | **HTTPS / device testing** | not stated | mandatory incl. tunnel for LAN device tests | **Mandatory** — geolocation + service worker are blocked on insecure origins; a LAN IP isn't secure. Now constitution-level. |
| 15 | **Mission-answer hiding** | omit targets for non-admins (in API doc) | elevated to security-critical rule | **Constitution-level rule** — targets returned only under `/admin`; matching server-side only. |
| 16 | **Sync strategy** | "when online, POST queue" | explicit foreground/online/manual triggers; **not** Background Sync API | **Bakenv2's explicit triggers** — Background-Sync-only silently never syncs on iOS Safari. |
| 17 | **PWA / state tooling** | Vite PWA + IndexedDB (unpinned specifics) | Pinia, Vue Router, `vite-plugin-pwa`, `idb` pinned | **Pinned** — prevents inconsistent choices across build sessions. |
| 18 | **GPS device states** | success/error only | + permission-denied + timeout | **Four distinct states** — collapsing them hides whether the user should wait or move. |
| 19 | **Logging** | none | server structured + client on-device log + Debug view | **Both halves required** — most failures happen on the phone, offline, and never reach the server. |
| 20 | **First-admin bootstrap** | admin flag, no origin story | seed from `ADMIN_EMAIL`/`ADMIN_PASSWORD` | **Seed-script bootstrap** — resolves the zero-admins-on-fresh-deploy chicken-and-egg. |
| 21 | **Deployment / hosting** | dev-setup only | Render/Railway recommendation + cost/ops table | **Kept** — concrete, reasoned default with the tradeoff table. |
| 22 | **Password / reset policy** | unstated | 8-char min; reset/email out of scope | **Kept** — explicit minimum; reset deferred with a documented manual path. |

**Deliberately left to a person** (not an agent's call — see `spec.md` §10): final hosting
account, `ADMIN_EMAIL`/`ADMIN_PASSWORD` values, real surveyed seed coordinates, exact point
values, riddle authorship, and whether any out-of-MVP item comes back in scope.

**Addendum, 2026-07-21:** row 22 above (password/reset policy) was revisited. Password reset is
now **in MVP scope** — see `spec.md` FR-5 and `architecture.md` §6 for the resolved design
(FastAPI-Users' built-in reset router + SendGrid). Row 22 is left unedited above as a historical
record of the original call; it no longer reflects current scope. Email *verification* at
registration remains out of scope, unchanged.
