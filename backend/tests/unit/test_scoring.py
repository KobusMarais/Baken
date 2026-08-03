from datetime import date, datetime, timezone

from app.scoring import get_week_start


def test_get_week_start_mid_week():
    # Wednesday 2026-07-22 10:00 SAST -> Monday 2026-07-20
    captured_at = datetime(2026, 7, 22, 8, 0, tzinfo=timezone.utc)  # 10:00 SAST
    assert get_week_start(captured_at) == date(2026, 7, 20)


def test_get_week_start_boundary_just_before_monday_local():
    # 2026-07-19 23:59:59 SAST (Sunday) -> previous week's Monday (2026-07-13)
    captured_at = datetime(2026, 7, 19, 21, 59, 59, tzinfo=timezone.utc)  # 23:59:59 SAST
    assert get_week_start(captured_at) == date(2026, 7, 13)


def test_get_week_start_boundary_exactly_monday_local():
    # 2026-07-20 00:00:00 SAST (Monday) -> that week (inclusive start)
    captured_at = datetime(2026, 7, 19, 22, 0, 0, tzinfo=timezone.utc)  # 00:00:00 SAST Mon
    assert get_week_start(captured_at) == date(2026, 7, 20)


def test_get_week_start_utc_and_local_disagree_on_week():
    # 2026-07-19 23:30 UTC = 2026-07-20 01:30 SAST -> Monday's week, though UTC is still Sunday
    captured_at = datetime(2026, 7, 19, 23, 30, tzinfo=timezone.utc)
    assert get_week_start(captured_at) == date(2026, 7, 20)
