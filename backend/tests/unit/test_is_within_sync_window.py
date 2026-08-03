"""test-plan.md unit #4 — is_within_sync_window. 48h + 2min drift."""
from datetime import datetime, timedelta, timezone

from app.scoring import is_within_sync_window

CAPTURED = datetime(2026, 7, 20, 8, 0, tzinfo=timezone.utc)


def test_synced_1h_after_capture_is_eligible():
    assert is_within_sync_window(CAPTURED, CAPTURED + timedelta(hours=1)) is True


def test_synced_exactly_48h_is_eligible():
    assert is_within_sync_window(CAPTURED, CAPTURED + timedelta(hours=48)) is True


def test_synced_48h_plus_drift_is_eligible():
    assert is_within_sync_window(CAPTURED, CAPTURED + timedelta(hours=48, minutes=2)) is True


def test_synced_48h_plus_drift_plus_one_second_is_not_eligible():
    assert (
        is_within_sync_window(CAPTURED, CAPTURED + timedelta(hours=48, minutes=2, seconds=1))
        is False
    )
