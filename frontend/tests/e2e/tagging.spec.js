// E2E-2 (US-2) — solo single tag. E2E-3 (US-3) — out of range, then recovery.
import { test, expect } from '@playwright/test'
import {
  FX1,
  FX2,
  FX3,
  near,
  far,
  uniqueEmail,
  adminToken,
  setMission,
  loginViaApi,
  getTagsMe,
  weekStartMonday,
  goToTagWithGeolocation,
} from './fixtures.js'

async function registerAndGoToTag(page, context, { email, displayName, geo }) {
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: geo.lat, longitude: geo.lon })

  await page.goto('/register')
  await page.getByLabel('Display name').fill(displayName)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password', { exact: true }).fill('password123')
  await page.getByLabel('Confirm password').fill('password123')
  await page.getByRole('button', { name: /create account/i }).click()
  await page.waitForURL('/')

  await page.getByRole('link', { name: 'Tag', exact: true }).click()
  await page.waitForTimeout(1500)
}

test.describe('E2E-2 solo single tag', () => {
  test('tag not the mission target -> success, base points only, no bonus', async ({ page, context, request }) => {
    const email = uniqueEmail('e2e2-nobonus')
    const admin = await adminToken(request)
    // A mission exists this week, but it targets FX1 — FX3 (what we tag) is not it.
    // Tagging FX3 specifically (rather than FX2) keeps this clear of other specs'
    // near-"now" FX2 activity, which could otherwise trigger an unrelated
    // tagged-together bonus purely from running back-to-back in the same suite.
    await setMission(request, admin, {
      weekStart: weekStartMonday(),
      type: 'single',
      title: 'Not the target this time',
      riddleText: 'A riddle pointing elsewhere.',
      targetLocationId: FX1.id,
    })

    await registerAndGoToTag(page, context, { email, displayName: 'E2E Two No Bonus', geo: near(FX3) })
    await page.getByRole('button', { name: /tap to tag/i }).click()

    await expect(page.getByText('Beacon planted.')).toBeVisible()
    await expect(page.getByText(`Matched: ${FX3.name}.`)).toBeVisible()
    await expect(page.locator('.pill--synced')).toBeVisible({ timeout: 10_000 })
    await expect(page.locator('.result-points')).toHaveText('+15 pts')

    const token = await loginViaApi(request, email, 'password123')
    const tags = await getTagsMe(request, token)
    expect(tags).toHaveLength(1)
    expect(tags[0].location.id).toBe(FX3.id)
    expect(tags[0].bonus_type).toBeNull()
  })

  test('tag the mission target -> success, riddle bonus shown', async ({ page, context, request }) => {
    const email = uniqueEmail('e2e2-bonus')
    const admin = await adminToken(request)
    await setMission(request, admin, {
      weekStart: weekStartMonday(),
      type: 'single',
      title: 'This is the target',
      riddleText: 'A riddle about a beacon.',
      targetLocationId: FX2.id,
    })

    await registerAndGoToTag(page, context, { email, displayName: 'E2E Two Bonus', geo: near(FX2) })
    await page.getByRole('button', { name: /tap to tag/i }).click()

    await expect(page.getByText('Beacon planted.')).toBeVisible()
    await expect(page.getByText(`Matched: ${FX2.name}.`)).toBeVisible()
    await expect(page.locator('.pill--synced')).toBeVisible({ timeout: 10_000 })
    await expect(page.locator('.result-points')).toContainText('riddle bonus applies once synced')

    const token = await loginViaApi(request, email, 'password123')
    const tags = await getTagsMe(request, token)
    expect(tags).toHaveLength(1)
    expect(tags[0].bonus_type).toBe('riddle')
    expect(tags[0].bonus_points).toBeGreaterThan(0)
  })
})

test.describe('E2E-3 out of range, then recovery', () => {
  test('far tap -> error, no tags row; near retry -> success', async ({ page, context, request }) => {
    const email = uniqueEmail('e2e3')
    await registerAndGoToTag(page, context, { email, displayName: 'E2E Three', geo: far(FX2) })

    await page.getByRole('button', { name: /tap to tag/i }).click()
    await expect(page.getByText('No beacon here.')).toBeVisible()
    await expect(page.getByText(/You're roughly \d+ m from the nearest tracked location/)).toBeVisible()

    const token = await loginViaApi(request, email, 'password123')
    expect(await getTagsMe(request, token)).toHaveLength(0)

    await goToTagWithGeolocation(page, context, near(FX2))
    await page.getByRole('button', { name: /tap to tag/i }).click()

    await expect(page.getByText('Beacon planted.')).toBeVisible()
    await expect(page.getByText(`Matched: ${FX2.name}.`)).toBeVisible()
    // Sync is fire-and-forget in the background — wait for it to actually land
    // before asserting server-side state, otherwise this races the sync request.
    await expect(page.locator('.pill--synced')).toBeVisible({ timeout: 10_000 })

    const tags = await getTagsMe(request, token)
    expect(tags).toHaveLength(1)
    expect(tags[0].location.id).toBe(FX2.id)
  })
})
