const BASE_URL = import.meta.env.VITE_API_BASE_URL

export class ApiError extends Error {
  constructor(code, message) {
    super(message)
    this.code = code
  }
}

async function request(path, { method = 'GET', body, token } = {}) {
  const headers = { 'Content-Type': 'application/json' }
  if (token) headers.Authorization = `Bearer ${token}`

  let response
  try {
    response = await fetch(`${BASE_URL}/api/v1${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new ApiError(
      'NETWORK_ERROR',
      "Couldn't reach the server. Check your connection and try again.",
    )
  }

  const data = response.status === 204 ? null : await response.json().catch(() => null)

  if (!response.ok) {
    const error = data?.error ?? { code: 'UNKNOWN_ERROR', message: 'Something went wrong.' }
    throw new ApiError(error.code, error.message)
  }

  return data
}

export const api = {
  register: (body) => request('/auth/register', { method: 'POST', body }),
  login: (body) => request('/auth/login', { method: 'POST', body }),
  forgotPassword: (body) => request('/auth/forgot-password', { method: 'POST', body }),
  resetPassword: (body) => request('/auth/reset-password', { method: 'POST', body }),
  me: (token) => request('/users/me', { token }),
  locations: (token) => request('/locations', { token }),
  currentMission: (token) => request('/missions/current', { token }),
  tagsMe: (token) => request('/tags/me', { token }),
  tagsSync: (tags, token) => request('/tags/sync', { method: 'POST', body: { tags }, token }),
  leaderboard: (range, token) => request(`/leaderboard?range=${range}`, { token }),
  adminLocations: (token) => request('/admin/locations', { token }),
  adminCreateLocation: (body, token) => request('/admin/locations', { method: 'POST', body, token }),
  adminUpdateLocation: (id, body, token) =>
    request(`/admin/locations/${id}`, { method: 'PATCH', body, token }),
  adminMission: (weekStart, token) =>
    request(`/admin/missions?week_start=${weekStart}`, { token }),
  adminSaveMission: (body, token) => request('/admin/missions', { method: 'PUT', body, token }),
  adminScoringConfig: (token) => request('/admin/scoring-config', { token }),
  adminCreateScoringConfig: (body, token) =>
    request('/admin/scoring-config', { method: 'POST', body, token }),
}
