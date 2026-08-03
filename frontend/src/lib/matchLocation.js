// Mirrors backend/app/scoring.py's haversine_distance_m / is_within_radius exactly —
// the match now lives in two places and both must agree (test-plan.md unit #1).
export const EARTH_RADIUS_M = 6_371_000
export const MATCH_RADIUS_M = 100 // must match backend app/constants.py MATCH_RADIUS_M

export function haversineDistanceM(lat1, lon1, lat2, lon2) {
  const toRad = (deg) => (deg * Math.PI) / 180
  const phi1 = toRad(lat1)
  const phi2 = toRad(lat2)
  const dphi = toRad(lat2 - lat1)
  const dlambda = toRad(lon2 - lon1)
  const a = Math.sin(dphi / 2) ** 2 + Math.cos(phi1) * Math.cos(phi2) * Math.sin(dlambda / 2) ** 2
  return 2 * EARTH_RADIUS_M * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a))
}

// Haversine great-circle distance <= radiusM. Inclusive at the boundary.
export function isWithinRadius(lat1, lon1, lat2, lon2, radiusM = MATCH_RADIUS_M) {
  return haversineDistanceM(lat1, lon1, lat2, lon2) <= radiusM
}

// Nearest location, and whether it's within radiusM. `distanceM` is still returned
// when out of range so the UI can show "you're roughly {n}m away".
export function matchLocation(lat, lon, locations, radiusM = MATCH_RADIUS_M) {
  let nearest = null
  let nearestDistanceM = Infinity

  for (const location of locations) {
    const distanceM = haversineDistanceM(lat, lon, location.latitude, location.longitude)
    if (distanceM < nearestDistanceM) {
      nearestDistanceM = distanceM
      nearest = location
    }
  }

  if (nearest && nearestDistanceM <= radiusM) {
    return { location: nearest, distanceM: nearestDistanceM }
  }
  return { location: null, distanceM: nearest ? nearestDistanceM : null }
}
