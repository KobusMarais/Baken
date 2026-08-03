// E2E-6 (US-6) — admin mission editing, preview, and the non-admin lockout.
import { test, expect } from '@playwright/test'
import {
  FX2,
  ADMIN_EMAIL,
  ADMIN_PASSWORD,
  uniqueEmail,
  registerViaApi,
  loginViaApi,
  weekStartMonday,
  API_BASE,
} from './fixtures.js'

test('admin changes the mission -> API reflects it -> preview as runner shows it with no target leak', async ({ page, request }) => {
  await page.goto('/login')
  await page.getByLabel('Email').fill(ADMIN_EMAIL)
  await page.getByLabel('Password').fill(ADMIN_PASSWORD)
  await page.getByRole('button', { name: 'Log in' }).click()
  await page.waitForURL('/')

  await page.getByRole('link', { name: 'Admin' }).click()
  await expect(page).toHaveURL(/\/admin/)
  await page.waitForTimeout(800)

  const weekInput = page.locator('input[type="date"]')
  await weekInput.fill(weekStartMonday())
  await weekInput.dispatchEvent('change')
  await page.waitForTimeout(500)

  await page.getByLabel('Mission title').fill('E2E Six Riddle')
  await page.locator('textarea').fill('Somewhere near water, high above the trees.')
  await page.locator('select').first().selectOption({ label: FX2.name })
  await page.getByRole('button', { name: /save mission/i }).click()
  await expect(page.locator('.toast')).toContainText('Mission saved')

  const adminToken = await loginViaApi(request, ADMIN_EMAIL, ADMIN_PASSWORD)
  const missionResp = await request.get(`${API_BASE}/admin/missions`, {
    params: { week_start: weekStartMonday() },
    headers: { Authorization: `Bearer ${adminToken}` },
  })
  const mission = await missionResp.json()
  expect(mission.title).toBe('E2E Six Riddle')
  expect(mission.target_location_id).toBe(FX2.id)

  // Preview as runner -> Home. Check both the rendered page AND the raw network
  // payload for /missions/current never leaks target_location_id(_2).
  const [currentMissionResponse] = await Promise.all([
    page.waitForResponse((r) => r.url().includes('/missions/current')),
    page.getByRole('link', { name: /preview as runner/i }).click(),
  ])
  const payload = await currentMissionResponse.json()
  expect(payload.title).toBe('E2E Six Riddle')
  expect(payload).not.toHaveProperty('target_location_id')
  expect(payload).not.toHaveProperty('target_location_id_2')
  expect(JSON.stringify(payload)).not.toContain('target_location')

  await expect(page.getByText('E2E Six Riddle')).toBeVisible()
})

test('non-admin: no Admin link, direct /admin navigation never renders the editor, API 403s', async ({ page, request }) => {
  const email = uniqueEmail('e2e6-nonadmin')
  await registerViaApi(request, { displayName: 'E2E Six NonAdmin', email })
  const nonAdminToken = await loginViaApi(request, email, 'password123')

  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill('password123')
  await page.getByRole('button', { name: 'Log in' }).click()
  await page.waitForURL('/')

  await expect(page.getByRole('link', { name: 'Admin' })).toHaveCount(0)

  await page.goto('/admin')
  await page.waitForTimeout(500)
  await expect(page.getByText('Mission', { exact: true })).toHaveCount(0)
  await expect(page.getByText('Locations', { exact: true })).toHaveCount(0)

  const resp = await request.get(`${API_BASE}/admin/locations`, {
    headers: { Authorization: `Bearer ${nonAdminToken}` },
  })
  expect(resp.status()).toBe(403)
  const body = await resp.json()
  expect(body.error.code).toBe('NOT_ADMIN')
})
