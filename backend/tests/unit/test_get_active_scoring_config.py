"""test-plan.md unit #3 — get_active_scoring_config."""
import logging
import uuid
from datetime import datetime, timezone

from app.models import ScoringConfig
from app.scoring import get_active_scoring_config


def _config(effective_from: datetime) -> ScoringConfig:
    return ScoringConfig(
        id=uuid.uuid4(),
        base_points=15,
        riddle_multiplier=10,
        together_bonus=20,
        segment_bonus=120,
        effective_from=effective_from,
        created_by=uuid.uuid4(),
    )


def test_one_version_tag_after_it():
    v1 = _config(datetime(2026, 1, 1, tzinfo=timezone.utc))
    tag_time = datetime(2026, 6, 1, tzinfo=timezone.utc)
    assert get_active_scoring_config(tag_time, [v1]) is v1


def test_two_versions_tag_between_uses_earlier():
    v1 = _config(datetime(2026, 1, 1, tzinfo=timezone.utc))
    v2 = _config(datetime(2026, 7, 1, tzinfo=timezone.utc))
    tag_time = datetime(2026, 3, 1, tzinfo=timezone.utc)
    assert get_active_scoring_config(tag_time, [v1, v2]) is v1


def test_tag_exactly_at_effective_from_is_inclusive():
    v1 = _config(datetime(2026, 1, 1, tzinfo=timezone.utc))
    v2 = _config(datetime(2026, 7, 1, tzinfo=timezone.utc))
    tag_time = datetime(2026, 7, 1, tzinfo=timezone.utc)
    assert get_active_scoring_config(tag_time, [v1, v2]) is v2


def test_tag_before_any_version_falls_back_to_earliest_and_warns(caplog):
    v1 = _config(datetime(2026, 1, 1, tzinfo=timezone.utc))
    v2 = _config(datetime(2026, 7, 1, tzinfo=timezone.utc))
    tag_time = datetime(2025, 1, 1, tzinfo=timezone.utc)

    with caplog.at_level(logging.WARNING):
        result = get_active_scoring_config(tag_time, [v1, v2])

    assert result is v1
    assert any(record.levelno == logging.WARNING for record in caplog.records)
