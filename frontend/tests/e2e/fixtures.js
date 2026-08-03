import { randomUUID } from 'node:crypto'
import { BACKEND_PORT, E2E_BACKEND_ENV } from './env.js'

export const API_BASE = `http://localhost:${BACKEND_PORT}/api/v1`

// spec.md §5 — canonical coords, ids assigned in seed order (RESTART IDENTITY each reset).
export const FX1 = { id: 1, name: 'Saasveld Trailhead', lat: -33.943, lon: 22.5765 }
export const FX2 = { id: 2, name: 'Cradock Pass Beacon', lat: -33.956, lon: 22.51 }
export const FX3 = { id: 3, name: 'Montagu Pass Lookout', lat: -33.97, lon: 22.46 }

// ~30m away (inside the 100m radius) / ~550m away (outside).
export function near(fx) {
  return { lat: fx.lat + 0.0003, lon: fx.lon }
}
export function far(fx) {
  return { lat: fx.lat + 0.005, lon: fx.lon }
}

export const ADMIN_EMAIL = E2E_BACKEND_ENV.ADMIN_EMAIL
export const ADMIN_PASSWORD = E2E_BACKEND_ENV.ADMIN_PASSWORD

export function uniqueEmail(label) {
  return `${label}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`
}

export async function registerViaApi(request, { displayName = 'API User', email, password = 'password123' } = {}) {
  const resp = await request.post(`${API_BASE}/auth/register`, {
    data: { display_name: displayName, email: email ?? uniqueEmail('user'), password },
  })
  if (!resp.ok()) throw new Error(`register failed: ${resp.status()} ${await resp.text()}`)
  return (await resp.json()).access_token
}

export async function loginViaApi(request, email, password) {
  const resp = await request.post(`${API_BASE}/auth/login`, { data: { email, password } })
  if (!resp.ok()) throw new Error(`login failed: ${resp.status()} ${await resp.text()}`)
  return (await resp.json()).access_token
}

export async function adminToken(request) {
  return loginViaApi(request, ADMIN_EMAIL, ADMIN_PASSWORD)
}

function authHeaders(token) {
  return { Authorization: `Bearer ${token}` }
}

export async function setMission(request, token, { weekStart, type = 'single', title, riddleText, targetLocationId, targetLocationId2 = null, direction = null }) {
  const resp = await request.put(`${API_BASE}/admin/missions`, {
    headers: authHeaders(token),
    data: {
      week_start: weekStart,
      type,
      title,
      riddle_text: riddleText,
      target_location_id: targetLocationId,
      target_location_id_2: targetLocationId2,
      direction,
    },
  })
  if (!resp.ok()) throw new Error(`setMission failed: ${resp.status()} ${await resp.text()}`)
  return resp.json()
}

export async function syncTag(request, token, { locationId, lat, lon, capturedAt, accuracyM = 5.0, clientTagId }) {
  const resp = await request.post(`${API_BASE}/tags/sync`, {
    headers: authHeaders(token),
    data: {
      tags: [
        {
          client_tag_id: clientTagId ?? randomUUID(),
          location_id: locationId,
          captured_at: capturedAt ?? new Date().toISOString(),
          latitude: lat,
          longitude: lon,
          accuracy_m: accuracyM,
        },
      ],
    },
  })
  if (!resp.ok()) throw new Error(`syncTag failed: ${resp.status()} ${await resp.text()}`)
  return (await resp.json()).results[0]
}

export async function getLeaderboard(request, token, range) {
  const resp = await request.get(`${API_BASE}/leaderboard?range=${range}`, { headers: authHeaders(token) })
  if (!resp.ok()) throw new Error(`getLeaderboard failed: ${resp.status()} ${await resp.text()}`)
  return resp.json()
}

export async function getTagsMe(request, token) {
  const resp = await request.get(`${API_BASE}/tags/me`, { headers: authHeaders(token) })
  if (!resp.ok()) throw new Error(`getTagsMe failed: ${resp.status()} ${await resp.text()}`)
  return resp.json()
}

// Africa/Johannesburg is fixed UTC+2, no DST — a plain offset is exact.
export function weekStartMonday(date = new Date()) {
  const sast = new Date(date.getTime() + 2 * 60 * 60 * 1000)
  const day = sast.getUTCDay() // 0 Sun .. 6 Sat, in shifted-instant terms
  const diff = (day === 0 ? -6 : 1) - day
  sast.setUTCDate(sast.getUTCDate() + diff)
  return sast.toISOString().slice(0, 10)
}

// Headless Chromium's mocked geolocation provider only reliably delivers a fresh
// getCurrentPosition() fix once per active watchPosition "session" — a second
// one-shot read on the same Tag.vue mount can hang until its own 15s timeout
// (discovered during Phase 10 manual verification; not an app bug — a plain
// navigation away + back reliably unsticks it). Use this before any GPS read
// after the first one in the same test.
export async function goToTagWithGeolocation(page, context, { lat, lon }) {
  await context.setGeolocation({ latitude: lat + 0.00001, longitude: lon })
  await page.getByRole('link', { name: 'Home', exact: true }).click()
  await page.waitForTimeout(200)
  await context.setGeolocation({ latitude: lat, longitude: lon })
  await page.getByRole('link', { name: 'Tag', exact: true }).click()
  await page.waitForTimeout(2000)
}

export async function fillAuthForm(page, { displayName, email, password = 'password123', confirmPassword }) {
  await page.getByLabel('Display name').fill(displayName)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByLabel('Confirm password').fill(confirmPassword ?? password)
}
