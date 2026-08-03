// E2E-10 (US-10) — admin locations: add, deactivate, history still resolves, no delete.
import { test, expect } from '@playwright/test'
import {
  ADMIN_EMAIL,
  ADMIN_PASSWORD,
  API_BASE,
  uniqueEmail,
  registerViaApi,
  loginViaApi,
  syncTag,
} from './fixtures.js'

test('admin adds + deactivates a location: appears/drops from GET /locations, tag history still resolves, no new tags against it, non-admin 403', async ({ page, request }) => {
  await page.goto('/login')
  await page.getByLabel('Email').fill(ADMIN_EMAIL)
  await page.getByLabel('Password').fill(ADMIN_PASSWORD)
  await page.getByRole('button', { name: 'Log in' }).click()
  await page.waitForURL('/')

  await page.getByRole('link', { name: 'Admin' }).click()
  await page.getByRole('button', { name: 'Locations' }).click()
  await page.waitForTimeout(500)

  const locationName = `E2E Ten Peak ${Date.now()}`
  await page.getByLabel('Name').fill(locationName)
  await page.locator('select').selectOption('peak')
  await page.getByLabel('Latitude').fill('-33.9')
  await page.getByLabel('Longitude').fill('22.3')
  await page.getByRole('button', { name: /add location/i }).click()
  await expect(page.locator('.toast')).toContainText('added')

  const runnerEmail = uniqueEmail('e2e10-runner')
  const runnerToken = await registerViaApi(request, { displayName: 'E2E Ten Runner', email: runnerEmail })

  const publicLocationsBefore = await (
    await request.get(`${API_BASE}/locations`, { headers: { Authorization: `Bearer ${runnerToken}` } })
  ).json()
  const created = publicLocationsBefore.find((l) => l.name === locationName)
  expect(created).toBeTruthy()

  const tagResult = await syncTag(request, runnerToken, {
    locationId: created.id,
    lat: created.latitude,
    lon: created.longitude,
  })
  expect(tagResult.status).toBe('created')

  // Deactivate through the admin UI — confirm it stays visible, marked Inactive
  // (no delete control anywhere, by design).
  const row = page.locator('.list-item', { hasText: locationName })
  await row.getByRole('button', { name: /deactivate/i }).click()
  await expect(page.locator('.toast')).toContainText('deactivated')
  await expect(row).toContainText('Inactive')
  await expect(row.getByRole('button', { name: /reactivate/i })).toBeVisible()

  const publicLocationsAfter = await (
    await request.get(`${API_BASE}/locations`, { headers: { Authorization: `Bearer ${runnerToken}` } })
  ).json()
  expect(publicLocationsAfter.find((l) => l.name === locationName)).toBeUndefined()

  // Tag history still resolves — no broken FK, no 404.
  const tagsMeResp = await request.get(`${API_BASE}/tags/me`, { headers: { Authorization: `Bearer ${runnerToken}` } })
  expect(tagsMeResp.status()).toBe(200)
  const tags = await tagsMeResp.json()
  expect(tags.find((t) => t.location.id === created.id)).toBeTruthy()

  // A brand-new tag attempt against the now-inactive location is rejected.
  const newAttempt = await syncTag(request, runnerToken, {
    locationId: created.id,
    lat: created.latitude,
    lon: created.longitude,
  })
  expect(newAttempt.status).toBe('rejected')
  expect(newAttempt.error.code).toBe('LOCATION_NOT_FOUND')

  // Non-admin equivalent calls -> 403.
  const nonAdminPost = await request.post(`${API_BASE}/admin/locations`, {
    headers: { Authorization: `Bearer ${runnerToken}` },
    data: { name: 'Should not work', type: 'peak', latitude: 0, longitude: 0 },
  })
  expect(nonAdminPost.status()).toBe(403)
})
