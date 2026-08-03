// test-plan.md unit #1 — mirrors backend/tests/unit/test_is_within_radius.py's fixtures
// and boundary cases exactly; both implementations must agree.
import { describe, expect, it } from 'vitest'
import { EARTH_RADIUS_M, haversineDistanceM, isWithinRadius } from './matchLocation'

// spec.md §5 fixtures
const FX1_CANONICAL = [-33.943, 22.5765]
const FX1_NEAR = [-33.9427, 22.5765] // ~30 m, inside
const FX1_FAR = [-33.938, 22.5765] // ~550 m, outside

// Move `lat` due north by exactly `meters` — a pure meridian offset is an exact
// great-circle distance under Haversine, so this gives a precise boundary point.
function northOffsetLat(lat, meters) {
  return lat + (meters / EARTH_RADIUS_M) * (180 / Math.PI)
}

describe('isWithinRadius', () => {
  it('matches exact canonical coords', () => {
    const [lat, lon] = FX1_CANONICAL
    expect(isWithinRadius(lat, lon, lat, lon)).toBe(true)
  })

  it('matches FX1_NEAR', () => {
    const [tagLat, tagLon] = FX1_NEAR
    const [locLat, locLon] = FX1_CANONICAL
    expect(isWithinRadius(tagLat, tagLon, locLat, locLon)).toBe(true)
  })

  it('does not match FX1_FAR', () => {
    const [tagLat, tagLon] = FX1_FAR
    const [locLat, locLon] = FX1_CANONICAL
    expect(isWithinRadius(tagLat, tagLon, locLat, locLon)).toBe(false)
  })

  it('matches just under 100m', () => {
    const [locLat, locLon] = FX1_CANONICAL
    const tagLat = northOffsetLat(locLat, 99)
    expect(isWithinRadius(tagLat, locLon, locLat, locLon)).toBe(true)
  })

  it('matches exactly 100m inclusive', () => {
    // Pin radiusM to the exact computed distance (not a "nice" 100.0) so the boundary
    // comparison is tested at true float equality, not fuzzed by geometry round-trip error.
    const [locLat, locLon] = FX1_CANONICAL
    const tagLat = northOffsetLat(locLat, 100)
    const distance = haversineDistanceM(tagLat, locLon, locLat, locLon)
    expect(isWithinRadius(tagLat, locLon, locLat, locLon, distance)).toBe(true)
  })

  it('does not match just over 100m', () => {
    const [locLat, locLon] = FX1_CANONICAL
    const tagLat = northOffsetLat(locLat, 101)
    expect(isWithinRadius(tagLat, locLon, locLat, locLon)).toBe(false)
  })
})
