"""test-plan.md unit #7 — should_score_tag."""
import uuid
from datetime import datetime, timedelta, timezone

from app.models import Tag
from app.scoring import get_week_start, should_score_tag

USER = uuid.uuid4()
LOCATION = 1
MONDAY = datetime(2026, 7, 20, 8, 0, tzinfo=timezone.utc)


def _tag(captured_at) -> Tag:
    return Tag(
        id=uuid.uuid4(),
        client_tag_id=uuid.uuid4(),
        user_id=USER,
        location_id=LOCATION,
        captured_at=captured_at,
        latitude=0,
        longitude=0,
    )


def test_no_prior_tag_this_week_scores():
    new_tag = _tag(MONDAY)
    assert should_score_tag([new_tag], new_tag) is True


def test_prior_tag_earlier_this_week_does_not_score_again():
    earlier = _tag(MONDAY)
    new_tag = _tag(MONDAY + timedelta(hours=2))
    assert should_score_tag([earlier, new_tag], new_tag) is False


def test_prior_tag_different_week_scores_as_new_opportunity():
    # The caller scopes should_score_tag's input to a single week (via get_week_start);
    # a prior tag from a different week is simply not in that list.
    previous_week_tag = _tag(MONDAY - timedelta(days=7))
    new_tag = _tag(MONDAY)
    assert get_week_start(previous_week_tag.captured_at) != get_week_start(new_tag.captured_at)

    this_week_tags = [t for t in [previous_week_tag, new_tag] if t.captured_at >= MONDAY]
    assert should_score_tag(this_week_tags, new_tag) is True
