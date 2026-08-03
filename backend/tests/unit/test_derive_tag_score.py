"""derive_tag_score — the composite derivation combining scoring-engine.md's §4 rules.
Complements the pinned-function tests (#1–#7) with the combination logic that wires them
together for POST /tags/sync and GET /tags/me.
"""
import uuid
from datetime import datetime, timedelta, timezone

from app.models import Location, Mission, ScoringConfig, Tag
from app.scoring import derive_tag_score, segment_bonus_tag_id

USER = uuid.uuid4()
OTHER_USER = uuid.uuid4()
ADMIN = uuid.uuid4()
TARGET_1 = 1
TARGET_2 = 2
OTHER_LOCATION = 3
MONDAY = datetime(2026, 7, 20, 8, 0, tzinfo=timezone.utc)


def _tag(user_id, location_id, captured_at, synced_at=None) -> Tag:
    return Tag(
        id=uuid.uuid4(),
        client_tag_id=uuid.uuid4(),
        user_id=user_id,
        location_id=location_id,
        captured_at=captured_at,
        synced_at=synced_at or captured_at,
        latitude=0,
        longitude=0,
    )


def _config() -> ScoringConfig:
    return ScoringConfig(
        id=uuid.uuid4(),
        base_points=15,
        riddle_multiplier=10,
        together_bonus=20,
        segment_bonus=120,
        effective_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
        created_by=ADMIN,
    )


def _single_mission(target_id) -> Mission:
    return Mission(
        id=uuid.uuid4(),
        week_start=MONDAY.date(),
        type="single",
        title="T",
        riddle_text="R",
        target_location_id=target_id,
        created_by=ADMIN,
    )


def _segment_mission(target_1, target_2) -> Mission:
    return Mission(
        id=uuid.uuid4(),
        week_start=MONDAY.date(),
        type="segment",
        title="T",
        riddle_text="R",
        target_location_id=target_1,
        target_location_id_2=target_2,
        created_by=ADMIN,
    )


def test_base_points_only_no_mission():
    tag = _tag(USER, TARGET_1, MONDAY)
    score = derive_tag_score(tag, _config(), None, [tag], [], None)
    assert score.scored is True
    assert score.base_points == 15
    assert score.bonus_points == 0
    assert score.bonus_type is None
    assert score.note is None


def test_riddle_bonus_applied_when_eligible():
    tag = _tag(USER, TARGET_1, MONDAY)
    mission = _single_mission(TARGET_1)
    score = derive_tag_score(tag, _config(), mission, [tag], [], None)
    assert score.bonus_type == "riddle"
    assert score.base_points == 15
    assert score.bonus_points == 135  # round_half_up(15 * 10) - 15


def test_riddle_bonus_not_applied_when_synced_late():
    tag = _tag(USER, TARGET_1, MONDAY, synced_at=MONDAY + timedelta(hours=50))
    mission = _single_mission(TARGET_1)
    score = derive_tag_score(tag, _config(), mission, [tag], [], None)
    assert score.bonus_type is None
    assert score.bonus_points == 0


def test_together_bonus_applied_with_eligible_partner():
    tag = _tag(USER, TARGET_1, MONDAY)
    partner = _tag(OTHER_USER, TARGET_1, MONDAY + timedelta(minutes=3))
    score = derive_tag_score(tag, _config(), None, [tag], [partner], None)
    assert score.bonus_type == "tagged_together"
    assert score.bonus_points == 20


def test_together_bonus_not_applied_when_partner_synced_late():
    tag = _tag(USER, TARGET_1, MONDAY)
    partner = _tag(
        OTHER_USER, TARGET_1, MONDAY + timedelta(minutes=3), synced_at=MONDAY + timedelta(hours=50)
    )
    score = derive_tag_score(tag, _config(), None, [tag], [partner], None)
    assert score.bonus_type is None
    assert score.bonus_points == 0


def test_already_tagged_this_week_scores_zero():
    first = _tag(USER, TARGET_1, MONDAY)
    retag = _tag(USER, TARGET_1, MONDAY + timedelta(hours=3))
    score = derive_tag_score(retag, _config(), None, [first, retag], [], None)
    assert score.scored is False
    assert score.base_points == 0
    assert score.bonus_points == 0
    assert score.note == "ALREADY_TAGGED_THIS_WEEK"


def test_segment_bonus_attributed_to_completing_tag_only():
    tag_1 = _tag(USER, TARGET_1, MONDAY)
    tag_2 = _tag(USER, TARGET_2, MONDAY + timedelta(minutes=45))
    mission = _segment_mission(TARGET_1, TARGET_2)
    week_tags = [tag_1, tag_2]
    winner_id = segment_bonus_tag_id(week_tags, mission)
    assert winner_id == tag_2.id  # the later capture completes it

    score_1 = derive_tag_score(tag_1, _config(), mission, [tag_1], [], winner_id)
    score_2 = derive_tag_score(tag_2, _config(), mission, [tag_2], [], winner_id)

    assert score_1.bonus_type is None
    assert score_1.bonus_points == 0
    assert score_2.bonus_type == "segment"
    assert score_2.bonus_points == 120


def test_segment_bonus_not_awarded_when_pair_incomplete():
    tag_1 = _tag(USER, TARGET_1, MONDAY)
    mission = _segment_mission(TARGET_1, TARGET_2)
    assert segment_bonus_tag_id([tag_1], mission) is None
