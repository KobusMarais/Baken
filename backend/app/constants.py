"""Named constants — README.md §Named constants. Defined once, referenced everywhere."""
from zoneinfo import ZoneInfo

MATCH_RADIUS_M = 100
TOGETHER_WINDOW_MIN = 10
SEGMENT_WINDOW_H = 24
SYNC_BONUS_WINDOW_H = 48
CLOCK_DRIFT_TOLERANCE_MIN = 2
WEEK_TZ = ZoneInfo("Africa/Johannesburg")
PASSWORD_MIN_LEN = 8
TOKEN_TTL_DAYS = 30
RESET_TOKEN_TTL_MIN = 60

# Not in README.md's pinned glossary (no spec value given) — a reasonable MVP choice for
# api-contract.md's "captured_at not more than a few minutes in the future" tags/sync check.
CAPTURED_AT_FUTURE_TOLERANCE_MIN = 5
