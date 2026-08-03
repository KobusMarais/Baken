"""Pure scoring/time-window functions — scoring-engine.md. No DB, no network, no clock
reads inside them (timestamps are always passed in) — see scoring-engine.md's own framing.
"""
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from math import atan2, cos, radians, sin, sqrt
from typing import Literal

from app.constants import (
    CLOCK_DRIFT_TOLERANCE_MIN,
    MATCH_RADIUS_M,
    SEGMENT_WINDOW_H,
    SYNC_BONUS_WINDOW_H,
    TOGETHER_WINDOW_MIN,
    WEEK_TZ,
)

logger = logging.getLogger(__name__)

EARTH_RADIUS_M = 6_371_000


def haversine_distance_m(tag_lat: float, tag_lon: float, loc_lat: float, loc_lon: float) -> float:
    """Great-circle distance in metres between two lat/lon points."""
    lat1, lon1, lat2, lon2 = (radians(v) for v in (tag_lat, tag_lon, loc_lat, loc_lon))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_M * atan2(sqrt(a), sqrt(1 - a))


def is_within_radius(
    tag_lat: float, tag_lon: float, loc_lat: float, loc_lon: float, radius_m: float = MATCH_RADIUS_M
) -> bool:
    """Haversine great-circle distance <= radius_m. Inclusive at the boundary."""
    return haversine_distance_m(tag_lat, tag_lon, loc_lat, loc_lon) <= radius_m


def get_week_start(captured_at: datetime) -> date:
    """Convert captured_at (UTC) to WEEK_TZ, then return the DATE of that week's Monday
    (Monday 00:00 local is inclusive to the new week)."""
    local = captured_at.astimezone(WEEK_TZ)
    return local.date() - timedelta(days=local.weekday())


def get_week_bounds_utc(week_start: date) -> tuple[datetime, datetime]:
    """UTC [start, end) for the local week beginning at week_start (a Monday)."""
    start_local = datetime(week_start.year, week_start.month, week_start.day, tzinfo=WEEK_TZ)
    end_local = start_local + timedelta(days=7)
    return start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc)


def get_active_scoring_config(captured_at: datetime, config_versions):
    """Return the version with the greatest effective_from that is <= captured_at (inclusive).
    If none qualifies, return the earliest version and log a WARNING (defined fallback)."""
    eligible = [v for v in config_versions if v.effective_from <= captured_at]
    if eligible:
        return max(eligible, key=lambda v: v.effective_from)

    earliest = min(config_versions, key=lambda v: v.effective_from)
    logger.warning(
        "scoring_config_fallback_to_earliest",
        extra={"action": "scoring_config_resolve", "outcome": "fallback_earliest"},
    )
    return earliest


def is_within_sync_window(
    captured_at: datetime,
    synced_at: datetime,
    window_hours: float = SYNC_BONUS_WINDOW_H,
    drift: float = CLOCK_DRIFT_TOLERANCE_MIN,
) -> bool:
    """Bonus-eligible iff (synced_at - captured_at) <= window_hours + drift. Inclusive."""
    return (synced_at - captured_at) <= timedelta(hours=window_hours, minutes=drift)


def is_tagged_together(
    tag_a, tag_b, window_minutes: float = TOGETHER_WINDOW_MIN, drift: float = CLOCK_DRIFT_TOLERANCE_MIN
) -> bool:
    """True iff SAME location_id, DIFFERENT user_id, and
    |tag_a.captured_at - tag_b.captured_at| <= window_minutes + drift. Inclusive.
    Pure time+location match ONLY — bonus eligibility is applied separately."""
    if tag_a.location_id != tag_b.location_id:
        return False
    if tag_a.user_id == tag_b.user_id:
        return False
    return abs(tag_a.captured_at - tag_b.captured_at) <= timedelta(minutes=window_minutes + drift)


def _find_segment_pair(user_week_tags, target_id, target_2_id, window_hours, drift):
    limit = timedelta(hours=window_hours, minutes=drift)
    target_tags = [t for t in user_week_tags if t.location_id == target_id]
    target_2_tags = [t for t in user_week_tags if t.location_id == target_2_id]
    for t1 in target_tags:
        for t2 in target_2_tags:
            if abs(t1.captured_at - t2.captured_at) <= limit:
                return t1, t2
    return None


def is_segment_complete(
    user_week_tags,
    target_id,
    target_2_id,
    window_hours: float = SEGMENT_WINDOW_H,
    drift: float = CLOCK_DRIFT_TOLERANCE_MIN,
) -> bool:
    """True iff the user has a tag at target_id AND a tag at target_2_id whose captured_at are
    within window_hours + drift of each other. Eligibility applied separately."""
    return _find_segment_pair(user_week_tags, target_id, target_2_id, window_hours, drift) is not None


def should_score_tag(existing_same_loc_week_tags, new_tag) -> bool:
    """True iff new_tag is the FIRST tag (lowest (captured_at, id)) for this
    (user_id, location_id, week). Later same-week same-location tags return False."""
    first = min(existing_same_loc_week_tags, key=lambda t: (t.captured_at, t.id))
    return first.id == new_tag.id


def round_half_up(value) -> int:
    """decimal.Decimal, ROUND_HALF_UP — leaderboard points are always whole and deterministic."""
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def has_eligible_together_partner(tag, candidate_tags) -> bool:
    """candidate_tags: other users' tags already fetched by the caller (same location,
    roughly within the time window) — this just applies the exact pure match + eligibility."""
    for other in candidate_tags:
        if is_tagged_together(tag, other) and is_within_sync_window(other.captured_at, other.synced_at):
            return True
    return False


def segment_bonus_tag_id(user_week_tags, mission):
    """Segment bonus is per-user-per-week, not per-tag (scoring-engine.md §4) — but
    GET /tags/me and POST /tags/sync display bonus_type per tag, so it's attributed to
    whichever tag in the qualifying pair completes it (the later capture, chronologically).
    Returns that tag's id, or None if no segment bonus applies this week."""
    if mission is None or mission.type != "segment":
        return None

    pair = _find_segment_pair(
        user_week_tags,
        mission.target_location_id,
        mission.target_location_id_2,
        SEGMENT_WINDOW_H,
        CLOCK_DRIFT_TOLERANCE_MIN,
    )
    if pair is None:
        return None

    t1, t2 = pair
    if not (
        is_within_sync_window(t1.captured_at, t1.synced_at)
        and is_within_sync_window(t2.captured_at, t2.synced_at)
    ):
        return None

    return max(t1, t2, key=lambda t: t.captured_at).id


BonusType = Literal["riddle", "segment", "tagged_together"]


@dataclass
class TagScore:
    scored: bool
    base_points: int
    bonus_points: int
    bonus_type: BonusType | None
    note: Literal["ALREADY_TAGGED_THIS_WEEK"] | None


def derive_tag_score(
    tag,
    config,
    mission,
    same_user_loc_week_tags,
    together_candidates,
    segment_bonus_tag_id_for_week,
) -> TagScore:
    """Per-tag points, freshly derived every time (never stored — constitution.md §2).

    same_user_loc_week_tags: this user's tags at tag.location_id this week (incl. tag itself).
    together_candidates: OTHER users' tags at tag.location_id near tag.captured_at.
    segment_bonus_tag_id_for_week: result of segment_bonus_tag_id() for this user/week, computed
    once by the caller (it depends on the whole week's tags, not just this one).
    """
    if not should_score_tag(same_user_loc_week_tags, tag):
        return TagScore(
            scored=False, base_points=0, bonus_points=0, bonus_type=None, note="ALREADY_TAGGED_THIS_WEEK"
        )

    base = config.base_points
    total = Decimal(base)
    bonus_type: BonusType | None = None
    eligible = is_within_sync_window(tag.captured_at, tag.synced_at)

    if (
        eligible
        and mission is not None
        and mission.type == "single"
        and tag.location_id == mission.target_location_id
    ):
        total = Decimal(base) * config.riddle_multiplier
        bonus_type = "riddle"

    if eligible and has_eligible_together_partner(tag, together_candidates):
        total += config.together_bonus
        if bonus_type is None:
            bonus_type = "tagged_together"

    if eligible and segment_bonus_tag_id_for_week == tag.id:
        total += config.segment_bonus
        if bonus_type is None:
            bonus_type = "segment"

    total_points = round_half_up(total)
    return TagScore(
        scored=True,
        base_points=base,
        bonus_points=total_points - base,
        bonus_type=bonus_type,
        note=None,
    )
