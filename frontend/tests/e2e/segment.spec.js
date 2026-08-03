// E2E-4 (US-4) — solo segment mission. The >24h no-bonus case is an API-only test
// (backend/tests/api/test_segment_bonus_window.py) per test-plan.md §2.
//
// The backend rejects any captured_at more than a couple of minutes in the future
// (clock-drift guard), so a "real tap now, then +45min" order isn't submittable —
// that later timestamp would be in the future relative to wall-clock reality. Instead:
// submit the EARLIER end (FX1) via the API with an explicit past captured_at, then tag
// the LATER/completing end (FX2) through a real, live browser tap "now" (45 min after
// FX1, comfortably inside the 24h window) — this still exercises the real tap ->
// sync -> segment-bonus-note pipeline for the tag that actually earns the bonus.
import { test, expect } from '@playwright/test'
import {
  FX1,
  FX2,
  near,
  uniqueEmail,
  adminToken,
  setMission,
  loginViaApi,
  registerViaApi,
  getTagsMe,
  syncTag,
  weekStartMonday,
} from './fixtures.js'

test('tag FX1 45 min ago (API), then FX2 now (real tap) -> base points + segment bonus on completion', async ({ page, context, request }) => {
  const email = uniqueEmail('e2e4')
  const admin = await adminToken(request)
  await setMission(request, admin, {
    weekStart: weekStartMonday(),
    type: 'segment',
    title: 'The full ridge',
    riddleText: 'Two ends, one ridge.',
    targetLocationId: FX1.id,
    targetLocationId2: FX2.id,
  })

  await registerViaApi(request, { displayName: 'E2E Four', email })
  const token = await loginViaApi(request, email, 'password123')

  const capturedAt1 = new Date(Date.now() - 45 * 60 * 1000).toISOString()
  const fx1Result = await syncTag(request, token, {
    locationId: FX1.id,
    lat: FX1.lat,
    lon: FX1.lon,
    capturedAt: capturedAt1,
  })
  expect(fx1Result.status).toBe('created')
  expect(fx1Result.bonus_type).toBeNull() // segment not complete yet

  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: near(FX2).lat, longitude: near(FX2).lon })

  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill('password123')
  await page.getByRole('button', { name: 'Log in' }).click()
  await page.waitForURL('/')

  await page.getByRole('link', { name: 'Tag', exact: true }).click()
  await page.waitForTimeout(1500)
  await page.getByRole('button', { name: /tap to tag/i }).click()

  await expect(page.getByText('Beacon planted.')).toBeVisible()
  await expect(page.getByText(`Matched: ${FX2.name}.`)).toBeVisible()
  await expect(page.locator('.pill--synced')).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('.result-points')).toContainText('segment bonus unlocks once both ends are tagged')

  const tags = await getTagsMe(request, token)
  expect(tags).toHaveLength(2)
  expect(tags.find((t) => t.location.id === FX1.id).bonus_type).toBeNull()
  const fx2Tag = tags.find((t) => t.location.id === FX2.id)
  expect(fx2Tag.bonus_type).toBe('segment')
  expect(fx2Tag.bonus_points).toBeGreaterThan(0)
})
