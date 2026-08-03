"""test-plan.md unit #5 — is_tagged_together. 10min + 2min drift, same location, diff user."""
import uuid
from datetime import datetime, timedelta, timezone

from app.models import Tag
from app.scoring import is_tagged_together

BASE_TIME = datetime(2026, 7, 20, 8, 0, tzinfo=timezone.utc)
USER_A = uuid.uuid4()
USER_B = uuid.uuid4()
LOCATION_1 = 1
LOCATION_2 = 2


def _tag(user_id, location_id, captured_at) -> Tag:
    return Tag(
        id=uuid.uuid4(),
        client_tag_id=uuid.uuid4(),
        user_id=user_id,
        location_id=location_id,
        captured_at=captured_at,
        latitude=0,
        longitude=0,
    )


def test_same_location_3min_apart_different_users_matches():
    a = _tag(USER_A, LOCATION_1, BASE_TIME)
    b = _tag(USER_B, LOCATION_1, BASE_TIME + timedelta(minutes=3))
    assert is_tagged_together(a, b) is True


def test_same_location_exactly_12min_apart_matches_inclusive():
    a = _tag(USER_A, LOCATION_1, BASE_TIME)
    b = _tag(USER_B, LOCATION_1, BASE_TIME + timedelta(minutes=12))
    assert is_tagged_together(a, b) is True


def test_same_location_13min_apart_does_not_match():
    a = _tag(USER_A, LOCATION_1, BASE_TIME)
    b = _tag(USER_B, LOCATION_1, BASE_TIME + timedelta(minutes=13))
    assert is_tagged_together(a, b) is False


def test_different_location_same_timestamp_does_not_match():
    a = _tag(USER_A, LOCATION_1, BASE_TIME)
    b = _tag(USER_B, LOCATION_2, BASE_TIME)
    assert is_tagged_together(a, b) is False


def test_same_user_same_location_within_window_does_not_match():
    a = _tag(USER_A, LOCATION_1, BASE_TIME)
    b = _tag(USER_A, LOCATION_1, BASE_TIME + timedelta(minutes=3))
    assert is_tagged_together(a, b) is False
