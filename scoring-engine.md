# Baken MVP — Scoring Engine (the tested core)

**Read after:** `data-model.md`, `api-contract.md`. **Owns:** how the `tags` event log becomes
points. This is the one part of the app that gets real, targeted tests (`test-plan.md`), because
it reads correctly but hides off-by-one and edge bugs. Every rule here obeys `constitution.md`
§2 (event log, versioned config, 48-hour cutoff, week-by-`captured_at`).

> Scoring is a **pure derivation** over `tags`. It is never stored as a running total. It lives
> in `backend/app/scoring.py` as small pure functions (no DB, no network, no clock reads inside
> them — timestamps are passed in) so each is unit-testable in isolation and the pre-push gate
> stays fast.

---

## 1. Named constants (defined once; see `README.md` §Named constants)

| Constant | Value | Used by |
|---|---|---|
| `MATCH_RADIUS_M` | `100` (metres) | `is_within_radius` |
| `TOGETHER_WINDOW_MIN` | `10` (minutes) | `is_tagged_together` |
| `SEGMENT_WINDOW_H` | `24` (hours) | `is_segment_complete` |
| `SYNC_BONUS_WINDOW_H` | `48` (hours) | `is_within_sync_window` |
| `CLOCK_DRIFT_TOLERANCE_MIN` | `2` (minutes) | **all** time-window comparisons |
| `WEEK_TZ` | `"Africa/Johannesburg"` | `get_week_start` |

**Drift applies to every time window.** The effective windows are therefore: together
`10 + 2 = 12 min`; segment `24 h + 2 min`; sync/bonus `48 h + 2 min`. Encode this as
`window + CLOCK_DRIFT_TOLERANCE`, never as a second hard literal (`12`, etc.).

**Rounding.** The only non-integer input is `riddle_multiplier` (`NUMERIC(5,2)`). A tag's total
is rounded to the nearest integer with **ROUND_HALF_UP** (use `decimal.Decimal`, not float) so
leaderboard points are always whole numbers and deterministic. `bonus_points = total − base`.

## 2. Boundary decisions (pinned — test each explicitly)

| Rule | Boundary | Decision |
|---|---|---|
| Radius match | distance exactly `100 m` | **Inclusive** — `distance <= MATCH_RADIUS_M` matches. |
| Week start | tag exactly at Monday 00:00 local | Belongs to the **new** week (start is inclusive). |
| Config version | `captured_at` exactly `== effective_from` | **Inclusive** — that version applies. |
| Config fallback | tag captured before any version's `effective_from` | Use the **earliest** version; log a `WARNING`. (In practice impossible — an initial version is seeded at genesis and `effective_from` can't be back-dated — but defined so it can never crash.) |
| Sync/bonus window | `synced_at − captured_at` exactly `48 h` (or `48 h + 2 min`) | **Inclusive** — eligible at exactly the boundary; not eligible one second past `48 h + drift`. |
| Together window | `|Δcaptured_at|` exactly `10 min` (or `12 min` with drift) | **Inclusive** at the boundary; not beyond. |
| Segment window | `|Δcaptured_at|` exactly `24 h` (or `24 h + 2 min`) | **Inclusive** at the boundary; not beyond. |

## 3. Pure functions (exact signatures)

Signatures are language-neutral but written Python-first (the backend). The **frontend mirrors
only `is_within_radius`** (`frontend/src/lib/matchLocation.js`) for the offline check; both sides
must agree, so both get the same boundary tests (`test-plan.md` unit #1).

```python
def is_within_radius(tag_lat, tag_lon, loc_lat, loc_lon, radius_m=MATCH_RADIUS_M) -> bool:
    """Haversine great-circle distance <= radius_m. Inclusive at the boundary."""

def get_week_start(captured_at) -> date:
    """Convert captured_at (UTC) to WEEK_TZ, then return the DATE of that week's Monday
       (Monday 00:00 local is inclusive to the new week)."""

def get_active_scoring_config(captured_at, config_versions) -> ScoringConfig:
    """Return the version with the greatest effective_from that is <= captured_at (inclusive).
       If none qualifies, return the earliest version and log a WARNING (defined fallback)."""

def is_within_sync_window(captured_at, synced_at,
                          window_hours=SYNC_BONUS_WINDOW_H,
                          drift=CLOCK_DRIFT_TOLERANCE_MIN) -> bool:
    """Bonus-eligible iff (synced_at - captured_at) <= window_hours + drift. Inclusive."""

def is_tagged_together(tag_a, tag_b,
                       window_minutes=TOGETHER_WINDOW_MIN,
                       drift=CLOCK_DRIFT_TOLERANCE_MIN) -> bool:
    """True iff SAME location_id, DIFFERENT user_id, and
       |tag_a.captured_at - tag_b.captured_at| <= window_minutes + drift. Inclusive.
       Pure time+location match ONLY — bonus eligibility is applied separately (§4)."""

def is_segment_complete(user_week_tags, target_id, target_2_id,
                        window_hours=SEGMENT_WINDOW_H,
                        drift=CLOCK_DRIFT_TOLERANCE_MIN) -> bool:
    """True iff the user has a tag at target_id AND a tag at target_2_id whose captured_at are
       within window_hours + drift of each other. Eligibility applied separately (§4)."""

def should_score_tag(existing_same_loc_week_tags, new_tag) -> bool:
    """True iff new_tag is the FIRST tag (lowest (captured_at, id)) for this
       (user_id, location_id, week). Later same-week same-location tags return False."""
```

`ScoringConfig` is the row's fields: `base_points`, `riddle_multiplier`, `together_bonus`,
`segment_bonus`, `effective_from`.

## 4. Derivation — points for a single tag

Points for one tag are computed as follows. **Bonus eligibility gates every bonus; base points
never depend on it.**

1. **Resolve config.** `config = get_active_scoring_config(tag.captured_at, versions)`
   (`constitution.md` §2).
2. **Base, deduplicated.** `week = get_week_start(tag.captured_at)`. If
   `should_score_tag(...) is False` → this tag contributes **0** (no base, no bonus); stop.
   Otherwise `base = config.base_points`, `total = base`.
3. **Eligibility.** `eligible = is_within_sync_window(tag.captured_at, tag.synced_at)`.
4. **Riddle bonus** (mission `single`): if `eligible` **and** the week's mission is `single`
   **and** `tag.location_id == mission.target_location_id`, then
   `total = round_half_up(base × config.riddle_multiplier)`. (This *replaces* base with
   `base × multiplier`; `bonus_type = "riddle"`, `bonus_points = total − base`.)
5. **Tagged-together bonus** (per tag): if `eligible` **and** there exists *another* user's tag
   `p` at the **same** `location_id` with `is_tagged_together(tag, p)` **and** `p` is itself
   bonus-eligible (`is_within_sync_window(p...)`), then `total += config.together_bonus`. **Both
   tags must be eligible** — if the partner synced late (> 48 h), neither side earns the together
   bonus for that pairing (this is exactly AC-4's second half). Capped at a pair: the existence of
   one qualifying partner adds the bonus once; additional partners add nothing.

**Segment bonus is per user per week, not per single tag.** For mission `segment`, after summing
the per-tag contributions above, add `config.segment_bonus` **once** to the user's week iff
`is_segment_complete(user_week_tags, target_id, target_2_id)` **and both** the target-1 and
target-2 tags are individually bonus-eligible. Base points for the two tags are unaffected.

**Weekly total for a user** = Σ (per-tag contributions for that week) + (segment bonus once, if
qualified).
**All-time total** = the same computation across all weeks (each tag scored under its own week's
rules and its own `captured_at` config version), summed.

### Reference implementation sketch

```python
def weekly_points(user_id, week_start, all_tags, missions_by_week, config_versions):
    mine = [t for t in all_tags
            if t.user_id == user_id and get_week_start(t.captured_at) == week_start]
    mission = missions_by_week.get(week_start)
    total = 0
    for tag in mine:
        cfg = get_active_scoring_config(tag.captured_at, config_versions)
        same = [t for t in mine if t.location_id == tag.location_id]
        if not should_score_tag(same, tag):
            continue                                   # re-tag: 0 (FR-16)
        pts = cfg.base_points
        eligible = is_within_sync_window(tag.captured_at, tag.synced_at)
        if eligible and mission and mission.type == "single" \
                and tag.location_id == mission.target_location_id:
            pts = round_half_up(cfg.base_points * cfg.riddle_multiplier)   # FR-23
        if eligible and has_eligible_together_partner(tag, all_tags):      # FR-25/26
            pts += cfg.together_bonus
        total += pts
    if mission and mission.type == "segment" \
            and segment_qualified(mine, mission, config_versions):        # FR-24/26
        total += config_for_week(mission, config_versions).segment_bonus
    return total
```

`has_eligible_together_partner`, `segment_qualified`, and `round_half_up` are thin wrappers over
the pure functions in §3 plus the eligibility rule in step 5. Keep them in `scoring.py` too; keep
them pure (pass data in, no DB inside).

## 5. Why it's built this way (design consequences)

- **Late-arriving tags need no score patching.** Because points derive from the log, a delayed
  tag simply changes the input set and the next computation reflects it. This is what makes the
  leaderboard eventually consistent within the 48-hour window (FR-31) without any mutable running
  total.
- **Editing scoring values never rewrites history.** Config is versioned by `captured_at`
  (`constitution.md` §2), so a new version only affects tags captured at/after its
  `effective_from` (AC-8).
- **The two window families are independent.** The together/segment *match* windows (10 min /
  24 h) are the gap between two `captured_at` moments. The sync/bonus window (48 h) is the gap
  between one tag's capture and its upload. Never conflate them.

## 6. Worked examples (tie to acceptance scenarios)

- **AC-2 (re-tag):** User tags L twice this week → `should_score_tag` returns True only for the
  first; weekly base for L counts once.
- **AC-3 (riddle):** Single-mission week, tag = target, eligible → tag total =
  `round_half_up(15 × 10.00) = 150`; plus base for any other tags.
- **AC-4 (together + 48 h):** A tags L 14:00 (syncs now, eligible); B tags L 14:04 (syncs +40 h,
  eligible) → `is_tagged_together` True, both eligible → each +`together_bonus`. If B syncs +50 h
  → B not eligible → **neither** earns the together bonus for that pairing; both keep base only.
- **AC-5 (segment):** Targets L1, L2. Tag L1 09:00 and L2 20:00 same day, both eligible →
  `is_segment_complete` True → +`segment_bonus` once. Tag L1 + non-target L3 → not complete → no
  segment bonus.
- **AC-8 (config version):** Base raised effective Wednesday. A Monday tag resolves to the old
  version (`effective_from <= Monday` is the old row); a Thursday tag resolves to the new one.
  Last week's leaderboard is unchanged on reload.

## 7. Testing

The functions in §3 and the derivation in §4 are covered by unit tests written **in the same
change as each function** (`test-plan.md` unit candidates #1–#7, #10). Every boundary in §2 gets
its own explicit test — that is the entire point of pinning them. The scoring engine is the
critical path: build and test it before the leaderboard and `tags/sync` scoring depend on it
(`build-plan.md` Phase 5).
