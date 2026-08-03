"""test-plan.md unit #1 — is_within_radius. Runs on both backend and frontend; both must agree."""
import math

from app.scoring import EARTH_RADIUS_M, haversine_distance_m, is_within_radius

# spec.md §5 fixtures
FX1_CANONICAL = (-33.9430, 22.5765)
FX1_NEAR = (-33.9427, 22.5765)  # ~30 m, inside
FX1_FAR = (-33.9380, 22.5765)  # ~550 m, outside


def _north_offset_lat(lat: float, meters: float) -> float:
    """Move `lat` due north by exactly `meters` (a pure meridian offset is an exact
    great-circle distance under Haversine, so this gives a precise boundary point)."""
    return lat + math.degrees(meters / EARTH_RADIUS_M)


def test_exact_canonical_coords_match():
    lat, lon = FX1_CANONICAL
    assert is_within_radius(lat, lon, lat, lon) is True


def test_fx1_near_matches():
    tag_lat, tag_lon = FX1_NEAR
    loc_lat, loc_lon = FX1_CANONICAL
    assert is_within_radius(tag_lat, tag_lon, loc_lat, loc_lon) is True


def test_fx1_far_does_not_match():
    tag_lat, tag_lon = FX1_FAR
    loc_lat, loc_lon = FX1_CANONICAL
    assert is_within_radius(tag_lat, tag_lon, loc_lat, loc_lon) is False


def test_just_under_100m_matches():
    loc_lat, loc_lon = FX1_CANONICAL
    tag_lat = _north_offset_lat(loc_lat, 99)
    assert is_within_radius(tag_lat, loc_lon, loc_lat, loc_lon) is True


def test_exactly_100m_matches_inclusive():
    # Pin radius_m to the exact computed distance (not a "nice" 100.0) so the boundary
    # comparison is tested at true float equality, not fuzzed by geometry round-trip error.
    loc_lat, loc_lon = FX1_CANONICAL
    tag_lat = _north_offset_lat(loc_lat, 100)
    distance = haversine_distance_m(tag_lat, loc_lon, loc_lat, loc_lon)
    assert is_within_radius(tag_lat, loc_lon, loc_lat, loc_lon, radius_m=distance) is True


def test_just_over_100m_does_not_match():
    loc_lat, loc_lon = FX1_CANONICAL
    tag_lat = _north_offset_lat(loc_lat, 101)
    assert is_within_radius(tag_lat, loc_lon, loc_lat, loc_lon) is False
