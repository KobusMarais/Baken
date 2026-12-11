# Baken MVP — UI / UX Specification

**Read after:** `spec.md`, `api-contract.md`. **Visual reference:** `baken-ui-mockup.html`
(open in a browser). **Owns:** the design system, every screen, every state, and the exact
copy. This is the level of detail an implementing agent needs to build the frontend **without
inventing wording, layout, or behaviour**. Where a screen calls an endpoint, the endpoint is
named; where a value comes from scoring, it points at `scoring-engine.md`.

> **Mobile-first, mobile-only, one-handed, offline-honest.** Baken is used outdoors, on a
> phone, often in bright sun and often with no signal. Design for a thumb, a 360–430 px wide
> viewport, glanceability at arm's length, and for the app to always tell the truth about what
> it does and doesn't yet know (GPS state, sync state). Never build a responsive desktop layout
> — `constitution.md` §5.

---

## 1. UX principles (the five that decide ties)

1. **The tag is sacred.** Capturing a tag must be one tap, always available, and never blocked
   by network. Every design decision that touches the Tag screen defers to reliability and
   instant feedback.
2. **Say what you know, when you know it.** GPS state, match result, and sync state are shown
   explicitly and immediately — never a spinner that hides whether the app is working. A tag is
   confirmed *captured* before it is *synced*, and the UI distinguishes the two.
3. **Don't leak the answer.** The riddle is the game. No screen, tooltip, or network payload
   reveals a mission's target location to a runner (`constitution.md` §3).
4. **Low pressure, not competitive pressure.** One mission a week, a friendly leaderboard, no
   streak-guilt, no red notification badges nagging the user back. Tone is warm and local.
5. **Fail forward.** Every error tells the user what to do next (reposition, wait for a fix,
   retry sync, grant permission) — never a dead end.

## 2. Design tokens

Taken from `baken-ui-mockup.html` (`:root`). Use CSS custom properties; do not hard-code hexes
in components.

### Colour

| Token | Hex | Role |
|---|---|---|
| `--bg-page` | `#EAEEE3` | App background (pale sage). |
| `--bg-card` | `#FBFAF5` | Card / surface. |
| `--forest` | `#2E4A3B` | Primary brand green (active nav, CTAs, "you"). |
| `--forest-deep` | `#1B2C22` | Headings, high-emphasis text. |
| `--sky` | `#5B93B8` | Secondary accent; single-mission badge family. |
| `--sky-pale` | `#DCEAF0` | Single-badge background. |
| `--stone` | `#A9895F` | Tertiary / mono labels. |
| `--stone-pale` | `#EDE3D3` | Subtle fills. |
| `--gold` | `#D3941F` | Beacon accent; points/bonus highlight; pending. |
| `--gold-pale` | `#F7E7C6` | Segment-badge background. |
| `--ink` | `#1C2620` | Body text. |
| `--ink-soft` | `#5E6A62` | Secondary text, captions. |
| `--line` | `#E1E0D4` | Borders, dividers. |
| `--error` | `#B5502E` | Error state (terracotta). |
| `--error-pale` | `#F3DFD4` | Error surface. |
| `--success` | `#3E7A52` | Success/synced. |

Semantic state colours: **success** = `--success`, **error/out-of-range** = `--error`,
**pending/waiting** = `--gold` on `--gold-pale`, **offline** = `--stone` on `--stone-pale`.

### Typography

| Token | Stack | Use |
|---|---|---|
| `--font-display` | `'Zilla Slab', Georgia, serif` | Headings, mission titles, screen H2s. |
| `--font-body` | `'Inter', -apple-system, sans-serif` | All body, buttons, inputs. |
| `--font-mono` | `'IBM Plex Mono', monospace` | Eyebrow labels, points, ranks, timestamps, GPS readout. |

Scale (px): display 28/24/21, title 17, body 15/14, caption 12/11, eyebrow 11 mono
uppercase +0.14em tracking. Line-height 1.35 body, 1.15 display. Never below 11 px.

### Space, shape, elevation, motion

- **Spacing** on a 4 px grid: 4, 8, 12, 16, 20, 24, 32. Screen gutter 20 px. Card padding 16 px.
- **Radius** `--radius: 16px` for cards/buttons; 999 px for pills/badges/avatars; 12 px inputs.
- **Elevation:** one soft shadow only — `0 2px 10px rgba(28,38,32,.06)`; a raised CTA/tag ring
  may use `0 6px 20px rgba(46,74,59,.28)`. Avoid heavy shadows.
- **Motion:** 150–220 ms ease-out for state changes; result cards slide+fade in (12 px). Respect
  `prefers-reduced-motion` (see §9). No motion on the leaderboard rows.
- **Touch targets:** minimum 44 × 44 px. The Tag ring is ≥ 200 px. Nav items ≥ 56 px tall.

## 3. Global structure

- **Viewport:** design at 390 px; fluid 320–430 px. Use `100dvh`, `env(safe-area-inset-*)` for
  notches and the home indicator. Lock to portrait. `theme-color` = `--forest` (PWA manifest,
  `architecture.md` §1).
- **Bottom tab bar** (persistent on the four runner screens): **Home · Tag · Leaderboard ·
  Profile**, mono labels, active tab in `--forest`. Fixed to the bottom above the safe-area
  inset. The Tag tab is the emphasised centre item. The tab bar is **hidden** on
  Welcome/Login/Register and on the Admin screen (which has its own back-nav header).
- **Headers:** Home has an illustrated hero (ridge SVG) with the wordmark and — for admins only —
  a gear button top-right. Other screens use an eyebrow label + H2. Admin uses a back-chevron
  header returning to Home.
- **Admin gear:** rendered **only** when `auth.user.is_admin === true`. Non-admins never see it,
  and the `/admin` route is guarded client-side (redirect) *and* server-side (`api-contract.md`
  👑 routes) — the UI hiding it is not the security boundary (FR-3).
- **Offline banner:** a slim top strip appears whenever `navigator.onLine === false`: "Offline —
  tags are saved and will sync when you're back." Dismissible per session; reappears on the next
  offline transition.

## 4. Component inventory

Each component lists its states. Build these once and reuse.

- **Button / CTA** (`cta-btn`): full-width, `--forest` fill, white text, radius 16. States:
  default, pressed (scale .98), disabled (`--line` fill, `--ink-soft` text), loading (inline
  spinner, label → "Working…"). Min height 52.
- **Tag ring** (`tag-ring`): large circular primary action. States: *ready* (green, "Tap to
  tag"), *acquiring* (pulsing, "Getting GPS fix…", disabled), *disabled-no-cache* (grey, "Locations not ready").
- **Text input / select** (`field`): label above (always present, never placeholder-only — a11y),
  12 px radius, `--line` border, focus ring `--forest` 2 px. Error variant: `--error` border +
  message below.
- **Badge** (mission type): `type-single` (`--sky-pale` bg, `#2E5A73` text) / `type-segment`
  (`--gold-pale` bg, `#8A5F0E` text). Text: "Single" / "Segment".
- **Bonus tag** (`bonus-tag`): gold pill on the mission card — "+150 pts bonus" (single, =
  `base×mult`) or "+120 pts bonus" (segment, = `segment_bonus`). Value comes from the current
  `scoring_config` (`GET /scoring-config` is admin-only, so the runner value is derived from the
  mission type + public config surfaced on the mission payload if exposed; if not exposed, omit
  the exact number and show "bonus available" — never invent a number).
- **Stat chip** (`stat-chip`): mono value + caption. Used in rows of three.
- **Result card** (`result-card`): success / error / pending / permission / timeout variants
  (§6 Tag). Icon + title + body + optional points row + sync pill.
- **Sync pill** (`sync-pill`): "Synced" (`--success`), "Pending" (`--gold`), "Syncing…".
- **Leaderboard row** (`lb-row`): rank badge (r1/r2/r3 medal colours, else plain) · avatar
  (initials) · name · mono points. "You" row highlighted with a left accent + "You" tag.
- **List item** (`list-item`): icon (synced check / pending clock) · name + timestamp · points.
- **Segmented control** (`segmented`): 2–3 options, one active; used for leaderboard range and
  admin sub-panels.
- **Toast:** transient bottom toast for sync results ("3 tags synced", "Couldn't reach the
  server — will retry"). Auto-dismiss 3 s; never used for GPS results (those are result cards).
- **Skeleton:** shimmer placeholders for cards/rows during load.
- **Empty state:** icon + one line + optional action.

## 5. Global states & patterns

- **Loading:** show skeletons, not blank screens or full-screen spinners. Home mission card,
  leaderboard rows, and profile lists each have a skeleton.
- **Empty:** every list has a defined empty state (see per-screen copy).
- **Error (network read):** a card with a short message + "Try again" that re-issues the request.
  Never a raw error code to the user (log the code, `architecture.md` §11).
- **Offline:** reads fall back to cached data where it exists (locations, last mission, own
  synced tags snapshot) with a "showing saved data" note; the Tag flow works fully offline.
- **Sync state:** the Profile "Pending" list and each result card's sync pill are the canonical
  sync surfaces. A manual **"Sync now"** control lives on the Profile screen and in the offline
  banner's expanded state (FR-37).

## 6. Screens

Eleven routes (added `/forgot-password` and `/reset-password` 2026-07-21). For each: **route ·
auth · data**, then layout, states, interactions, copy.

### 6.1 Welcome — `/welcome` · public · none
First-run / logged-out landing. Illustrated ridge, wordmark **BAKEN**, one-line concept, two
buttons: **Create account** (primary → `/register`), **Log in** (secondary → `/login`).
- Copy (concept): "Tag the mountains around George. Solve the weekly riddle. Run with your
  people."
- If a valid token already exists in IndexedDB, skip Welcome → Home on launch.

### 6.2 Log in — `/login` · public · `POST /auth/login`
Fields: **Email**, **Password**. Primary **Log in**. A "Forgot password?" link goes to
`/forgot-password` (§6.2a, added 2026-07-21, FR-5).
- **Validation (client):** email non-empty & looks like an email; password non-empty.
- **States:** submitting (button "Working…", inputs disabled); error `INVALID_CREDENTIALS` →
  inline under the form: "Email or password is incorrect." Network error → "Couldn't reach the
  server. Check your connection and try again."
- **Success:** store `{access_token, user}`, cache locations (`GET /locations`) **before**
  navigating, then → Home (FR-18).

### 6.2a Forgot password — `/forgot-password` · public · `POST /auth/forgot-password`
Added 2026-07-21 (FR-5). Single **Email** field, primary **Send reset link**, a **Back to login**
link.
- **Validation (client):** email non-empty & looks like an email.
- **States:** submitting ("Working…", input disabled). The response is always a success message
  — the UI never reveals whether the email was registered.
- **Success:** replace the form with a confirmation: "If that email is registered, we've sent a
  reset link. Check your inbox." Network error → same message as Login's network-error state.

### 6.2b Reset password — `/reset-password?token=…` · public · `POST /auth/reset-password`
Added 2026-07-21 (FR-5). Reached only via the emailed link, which carries the token as a query
param. Fields: **New password**, **Confirm password**. Primary **Set new password**.
- **Validation (client):** password ≥ 8 chars (`PASSWORD_MIN_LEN`); password === confirm. Mirror
  server-side (FR-4).
- **Missing/malformed token** (no `token` param at all): skip the form, show "This reset link is
  invalid. Request a new one," with a link back to `/forgot-password`.
- **Errors:** `400 INVALID_OR_EXPIRED_TOKEN` → "This link has expired or was already used.
  Request a new one," with a link back to `/forgot-password`.
- **Success:** confirmation message + **Log in** button → `/login`. Does **not** auto-login (the
  user re-enters their new password once, for confidence it was saved correctly).

### 6.3 Register — `/register` · public · `POST /auth/register`
Fields: **Display name**, **Email**, **Password**, **Confirm password**. Primary **Create
account**. There is **no** "sign up as admin" control anywhere (FR-2, US-1).
- **Validation (client, before submit):** all fields non-empty; valid email; password ≥ 8 chars
  (`PASSWORD_MIN_LEN`); password === confirm. Show the first failing rule inline. Mirror
  server-side (FR-4).
- **Errors:** `409 EMAIL_ALREADY_REGISTERED` → "That email is already registered. Log in
  instead?" (link to `/login`). `400 VALIDATION_ERROR` → map to the offending field.
- **Success:** auto-login (one response), cache locations, → Home (FR-1).

### 6.4 Home — `/` (`home`) · 🔒 · `GET /missions/current`, own stats
Landing after login. Hero (ridge SVG, wordmark, admin gear if admin), greeting ("Welcome back,
{display_name}"), then:
- **"This week's baken"** card: mission `type` badge, **bonus tag**, **mission title**, **riddle
  text** (verbatim `riddle_text` — the answer is never shown), and a meta row ("Ends {local
  Sun 23:59}", derived from `ends_at`). The card **never** renders a target location name.
- **Stat row (3 chips):** pts this week · weekly rank · locations tagged (from leaderboard `me`
  + `GET /tags/me` count).
- **CTA:** "Tag a location →" (→ Tag).
- **No-mission state (FR-27):** card becomes a calm empty state — badge/title/riddle replaced by
  "No mission set this week. Tagging still earns base points — go plant a beacon." CTA unchanged.
- **Loading:** skeleton card + skeleton chips. **Read error:** show last cached mission with a
  "showing saved data" note if available, else the "Try again" error card.

### 6.5 Tag — `/tag` · 🔒 · client GPS + cached locations; `POST /tags/sync` (async)
The core screen. Header "Plant your beacon" + a **GPS status line** (mono): live state + accuracy.
One big **Tag ring**. A hint line: "Captures your GPS position and the current time — works even
with no signal. Checked against a 100 m radius." Below, a **result card** appears after each tap.

**GPS status line** reflects live `navigator.geolocation.watchPosition`:
- Acquiring: "Getting GPS fix…" (amber dot).
- Locked: "GPS locked · ±{accuracy}m accuracy" (green dot) — accuracy is the real
  `coords.accuracy` (FR-10), never a hard-coded "±6 m".
- Denied: "Location permission needed" (red dot).

**Tap behaviour:** read the current position + device clock, run the client-side 100 m match
(`matchLocation.js`, mirrors `is_within_radius`) against the **cached** locations list, show the
matching result card immediately, and — on a match — generate `client_tag_id`, write to
`pending_tags`, and attempt sync in the background (FR-14/15). All four outcomes have distinct
copy (FR-13, `architecture.md` §13):

| Outcome | Card | Title | Body | Points row |
|---|---|---|---|---|
| **Success (match)** | success (`--success`) | "Beacon planted." | "Matched: **{name}**." For a single-riddle target add nothing that reveals it's the target beyond normal scoring; for a segment end: "one end of this week's segment. Tag **{other end name}** within 24 h to unlock the segment bonus." | "+{base} pts" + note (e.g. "base — riddle bonus applies once synced" or "base — segment bonus unlocks once both ends are tagged") + sync pill. |
| **Out of range** | error (`--error`) | "No beacon here." | "You're roughly {distance} m from the nearest tracked location. Move closer and tap again." | — |
| **Permission denied** | error | "Location access is off." | "Baken needs your location to tag a beacon. Turn it on for this site, then tap again." + a "How to enable" affordance (opens instructions; on supported browsers re-triggers the prompt). | — |
| **Timeout / no fix** | pending (`--gold`) | "Still finding you." | "Couldn't get a GPS fix yet — common under trees or cliffs. Hold still a moment, or move to open sky, then tap again." | — |
| **Already tagged this week** | success-muted | "Already tagged this week." | "You've already scored **{name}** this week. Tagged again — but no extra points until next week." | shows the tag logged, "+0 pts". |

**Segment-end copy is important and was a real mockup bug (gap-analysis #19): never show
"×10" or "base × 10 riddle" for a segment.** Single-riddle target = riddle multiplier; segment =
flat `segment_bonus`, and the bonus is *pending* until both ends are tagged. Follow the table.

**Sync feedback:** the success card's pill is "Pending" until the background sync confirms, then
flips to "Synced" without a reload. If offline, it stays "Pending" and the offline banner
explains why.

**No-cache guard:** if the locations cache is empty and the device is offline, the ring is
disabled with "Locations not ready — connect once to download them." (FR-18.)

### 6.6 Leaderboard — `/leaderboard` · 🔒 · `GET /leaderboard?range=`
Eyebrow "Leaderboard", a **segmented control**: **This week · Last week · All-time**
(→ `range=week|last_week|all_time`). Rows: top 10 (rank badge, avatar initials, name, mono
points). The requesting user's **own row is always shown**, highlighted, even if outside the top
10 (rendered pinned below the list with a subtle divider when rank > 10) (FR-29, AC-7).
- **Eventual-consistency hint:** a small footnote when `eventually_consistent` is true: "Scores
  can still change as tags sync in."
- **Empty (no tags yet this range):** "No tags yet this {week}. Be the first — go tag a beacon."
- **Loading:** 6 skeleton rows. **Own row while unranked:** show "—" points and "Tag a location
  to get on the board."

### 6.7 Profile — `/profile` · 🔒 · `GET /tags/me`, leaderboard `me`, local queue, `client_log`
Header: avatar (initials), display name, "Member since {month year} · {n} locations tagged".
Stat row (3): this week · all-time pts · rank. Then two lists:
- **Synced** (from `GET /tags/me`): list items with a green check, name, "{day} · {HH:MM}"
  (local), and points ("+150", "+15"). Empty: "No synced tags yet."
- **Pending sync** (from the `pending_tags` IndexedDB queue, FR-32): amber clock, name,
  "Captured {HH:MM} · queued", points "—". A **"Sync now"** button appears when the queue is
  non-empty. Footnote: "Will upload once you're back in signal." Empty: hide the section (or
  "Nothing waiting to sync.").
- **Debug log** (collapsible, bottom): a plain-language list of recent `client_log` entries
  (`architecture.md` §11) — GPS attempts, match results, queue writes, sync attempts, errors —
  most-recent first, with a **"Copy as text"** action. This is a required MVP surface, not
  optional polish. Copy header: "Debug log — the last things the app did on this phone."
- **Log out** control at the bottom (clears the token + local state; returns to Welcome).

### 6.8 Admin · Mission Editor — `/admin` (tab: Mission) · 👑 · `GET/PUT /admin/missions`
Back-chevron header ("Admin · Week of {date}"), a segmented control **Mission · Locations ·
Scoring**. Mission panel fields:
- **Week** select — defaults to the upcoming Monday with no mission, else the current week
  (FR-21); can pick any Monday to pre-schedule.
- **Mission title** (text), **Mission type** toggle (Single location / Segment), **Location A**
  select, **Location B** select (shown only for Segment), **Riddle text** (textarea).
- Location selects are populated from `GET /admin/locations` (active only for picking targets).
- **Save mission** (`PUT /admin/missions`, upsert on `week_start`). On save: toast "Mission
  saved for week of {date}." Then **"Preview as runner →"** navigates to Home rendering the saved
  mission — the same component runners see, with the target **not** revealed (US-6). There is no
  separate preview renderer.
- **Validation** mirrors `api-contract.md`: title & riddle non-empty; segment requires two
  distinct active targets; single hides/ignores Location B.
- **Empty week (`404 MISSION_NOT_FOUND`):** show a blank editor for that week, not an error.

### 6.9 Admin · Location Manager — `/admin` (tab: Locations) · 👑 · `GET/POST/PATCH /admin/locations`
List of **all** locations including inactive (marked "Inactive"). Each row: name, type, coords,
active toggle. **Add location** form: name, type (peak/trailhead/other), latitude, longitude,
elevation (optional), range (optional) → `POST`. Deactivate/reactivate flips `is_active` via
`PATCH` (US-10, FR-34). **There is no delete control anywhere** — by design. Inactive rows stay
visible and reactivatable. Toast on each mutation. Coordinate inputs validate lat ∈ [-90,90],
lon ∈ [-180,180].

### 6.10 Admin · Scoring Config — `/admin` (tab: Scoring) · 👑 · `GET/POST /admin/scoring-config`
Shows the **current effective** values and the **version history** (most recent first, read-only
rows). A form to **append a new version**: base points, riddle multiplier, together bonus,
segment bonus, **effective from** (date/time, defaults to now; must be now/future). **Save new
version** → `POST` (never edits history, US-11, FR-35). Reject a past `effective_from` inline:
"Effective-from can't be in the past — that would rewrite already-scored tags." Explain the model
in one line: "New versions only affect tags captured on or after their effective date."

## 7. Data-to-UI mapping (quick reference)

| Screen element | Source | Notes |
|---|---|---|
| Home mission card | `GET /missions/current` | Never renders target ids/names. |
| Home/Profile stats | `GET /leaderboard` (`me`) + `GET /tags/me` | Live. |
| Tag match | cached `locations` + `matchLocation.js` | Offline; server re-checks on sync. |
| Tag → server | `POST /tags/sync` (batch, background) | Idempotent; pill reflects result. |
| Leaderboard | `GET /leaderboard?range=` | `me` always present. |
| Profile synced | `GET /tags/me` | Sorted desc. |
| Profile pending | `pending_tags` (IndexedDB) | Removed on confirmed sync. |
| Debug log | `client_log` (IndexedDB) | Copy-as-text. |
| Admin forms | `/admin/*` | Only place target ids exist. |

## 8. Copy library (canonical — use verbatim)

- Offline banner: "Offline — tags are saved and will sync when you're back."
- No mission: "No mission set this week. Tagging still earns base points — go plant a beacon."
- Out of range: "No beacon here. You're roughly {d} m from the nearest tracked location. Move
  closer and tap again."
- Permission denied: "Location access is off. Baken needs your location to tag a beacon. Turn it
  on for this site, then tap again."
- GPS timeout: "Still finding you. Couldn't get a GPS fix yet — common under trees or cliffs.
  Hold still a moment, or move to open sky, then tap again."
- Already tagged: "Already tagged this week. Tagged again — but no extra points until next week."
- Sync success toast: "{n} tag{s} synced."
- Sync failure toast: "Couldn't reach the server — we'll keep your tags and retry."
- Locations not ready: "Locations not ready — connect once to download them."
- Forgot password sent: "If that email is registered, we've sent a reset link. Check your
  inbox."
- Reset link invalid/expired: "This link has expired or was already used. Request a new one."
- Eventual consistency: "Scores can still change as tags sync in."

Tone: warm, local, plain. No exclamation-mark spam, no gamified guilt, no emoji.

## 9. Accessibility baseline (MVP-appropriate, cost-free if done from the start)

- **Labels:** every input has a visible `<label>` tied by `for`/`id` (never placeholder-only).
  Icon-only buttons (gear, back, sync) have `aria-label`.
- **Contrast:** body/`--ink` on `--bg-card` and white on `--forest` meet WCAG AA (≥ 4.5:1). Do
  **not** put `--gold` text on white for body copy (fails AA) — gold is for large numerals/pills
  on pale backgrounds only. Verify any new pairing.
- **Touch targets:** ≥ 44 × 44 px; spacing ≥ 8 px between adjacent targets.
- **Focus:** visible focus ring (`--forest`, 2 px) on all interactive elements for keyboard/switch
  users; logical DOM order; the Tag ring is reachable and activatable via keyboard/Enter.
- **State, not just colour:** success/error/pending are conveyed by icon + text, never colour
  alone (colour-blind safe). Sync pills carry text.
- **Motion:** honour `prefers-reduced-motion: reduce` — disable slide/pulse, keep instant
  state changes.
- **Dynamic type:** layout survives 200% text zoom without clipping; use rem/relative units.
- **Screen reader:** result cards use `role="status"` / `aria-live="polite"` so a tag result is
  announced. The offline banner is `aria-live="polite"`.
- **Language:** `<html lang="en">` (copy is South African English; keep it consistent).

## 10. Motion & haptics

- Result card in: 180 ms slide-up + fade. Tab change: instant (no horizontal slide that could
  feel laggy on low-end phones). Sync pill Pending→Synced: 150 ms cross-fade.
- **Haptics (where supported, `navigator.vibrate`):** a short 15 ms tick on a successful tag; a
  double 10 ms on out-of-range. Never on read/navigation. Gate behind support checks; never
  required for feedback (the result card is the real feedback).

## 11. What NOT to ship from the mockup (demo affordances)

`baken-ui-mockup.html` contains review-only controls that must **not** reach production
(gap-analysis, mockup section):

- The **"Simulate success / Simulate no match"** buttons on the Tag screen — the real Tag button
  always attempts a genuine GPS read.
- The **"Welcome / Runner view / Admin view"** mode switch — a static-file convenience only.
- Any hard-coded sample data (names, "±6 m", "18 locations tagged") — replace with live data.
- The mockup's illustrative hero SVG and design tokens **do** ship; the interactivity stubs do
  not.
