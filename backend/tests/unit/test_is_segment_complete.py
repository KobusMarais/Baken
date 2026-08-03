"""test-plan.md unit #6 — is_segment_complete. 24h + 2min drift."""
import uuid
from datetime import datetime, timedelta, timezone

from app.models import Tag
from app.scoring import is_segment_complete

BASE_TIME = datetime(2026, 7, 20, 9, 0, tzinfo=timezone.utc)
USER = uuid.uuid4()
TARGET_1 = 1
TARGET_2 = 2
UNRELATED = 3


def _tag(location_id, captured_at) -> Tag:
    return Tag(
        id=uuid.uuid4(),
        client_tag_id=uuid.uuid4(),
        user_id=USER,
        location_id=location_id,
        captured_at=captured_at,
        latitude=0,
        longitude=0,
    )


def test_both_targets_45min_apart_is_complete():
    tags = [_tag(TARGET_1, BASE_TIME), _tag(TARGET_2, BASE_TIME + timedelta(minutes=45))]
    assert is_segment_complete(tags, TARGET_1, TARGET_2) is True


def test_both_targets_25h_apart_is_not_complete():
    tags = [_tag(TARGET_1, BASE_TIME), _tag(TARGET_2, BASE_TIME + timedelta(hours=25))]
    assert is_segment_complete(tags, TARGET_1, TARGET_2) is False


def test_one_target_plus_unrelated_location_is_not_complete():
    tags = [_tag(TARGET_1, BASE_TIME), _tag(UNRELATED, BASE_TIME + timedelta(minutes=45))]
    assert is_segment_complete(tags, TARGET_1, TARGET_2) is False
