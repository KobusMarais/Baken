// E2E-5 (US-5) — two runners tag together. Third-user cap and different-location
// non-match are API-only tests (backend/tests/api/test_together_bonus_edge_cases.py).
import { test, expect } from '@playwright/test'
import {
  FX1,
  FX2,
  near,
  uniqueEmail,
  adminToken,
  setMission,
  loginViaApi,
  getTagsMe,
  weekStartMonday,
  goToTagWithGeolocation,
} from './fixtures.js'

async function registerAndTapNear(page, context, { email, displayName, fx }) {
  await context.grantPermissions(['geolocation'])
  await context.setGeolocation({ latitude: near(fx).lat, longitude: near(fx).lon })

  await page.goto('/register')
  await page.getByLabel('Display name').fill(displayName)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password', { exact: true }).fill('password123')
  await page.getByLabel('Confirm password').fill('password123')
  await page.getByRole('button', { name: /create account/i }).click()
  await page.waitForURL('/')

  await page.getByRole('link', { name: 'Tag', exact: true }).click()
  await page.waitForTimeout(1500)
  await page.getByRole('button', { name: /tap to tag/i }).click()
  await expect(page.getByText('Beacon planted.')).toBeVisible()
  await expect(page.locator('.pill--synced')).toBeVisible({ timeout: 10_000 })
}

test('two users tag FX1 within minutes -> both earn the together bonus; extend to FX2 (segment) -> stacked bonus', async ({ browser, request }) => {
  const emailA = uniqueEmail('e2e5-a')
  const emailB = uniqueEmail('e2e5-b')

  const admin = await adminToken(request)
  await setMission(request, admin, {
    weekStart: weekStartMonday(),
    type: 'segment',
    title: 'Together on the ridge',
    riddleText: 'Bring a friend.',
    targetLocationId: FX1.id,
    targetLocationId2: FX2.id,
  })

  const contextA = await browser.newContext()
  const contextB = await browser.newContext()
  const pageA = await contextA.newPage()
  const pageB = await contextB.newPage()

  await registerAndTapNear(pageA, contextA, { email: emailA, displayName: 'E2E Five A', fx: FX1 })
  await registerAndTapNear(pageB, contextB, { email: emailB, displayName: 'E2E Five B', fx: FX1 })

  const tokenA = await loginViaApi(request, emailA, 'password123')
  const tokenB = await loginViaApi(request, emailB, 'password123')

  const fx1TagsA = await getTagsMe(request, tokenA)
  const fx1TagsB = await getTagsMe(request, tokenB)
  expect(fx1TagsA[0].bonus_type).toBe('tagged_together')
  expect(fx1TagsA[0].bonus_points).toBeGreaterThan(0)
  expect(fx1TagsB[0].bonus_type).toBe('tagged_together')
  expect(fx1TagsB[0].bonus_points).toBeGreaterThan(0)

  // Both continue to FX2 (the segment's other end) within minutes of each other.
  await goToTagWithGeolocation(pageA, contextA, near(FX2))
  await pageA.getByRole('button', { name: /tap to tag/i }).click()
  await expect(pageA.getByText('Beacon planted.')).toBeVisible()
  await expect(pageA.locator('.pill--synced')).toBeVisible({ timeout: 10_000 })

  await goToTagWithGeolocation(pageB, contextB, near(FX2))
  await pageB.getByRole('button', { name: /tap to tag/i }).click()
  await expect(pageB.getByText('Beacon planted.')).toBeVisible()
  await expect(pageB.locator('.pill--synced')).toBeVisible({ timeout: 10_000 })

  const finalTagsA = await getTagsMe(request, tokenA)
  const finalTagsB = await getTagsMe(request, tokenB)
  expect(finalTagsA).toHaveLength(2)
  expect(finalTagsB).toHaveLength(2)

  const fx2TagA = finalTagsA.find((t) => t.location.id === FX2.id)
  const fx2TagB = finalTagsB.find((t) => t.location.id === FX2.id)
  // Both the together bonus (this tap) and the segment bonus (completes A's/B's own
  // pair) apply — derive_tag_score checks together before segment, so the label
  // shown is "tagged_together", but bonus_points reflects both bonuses stacked.
  for (const tag of [fx2TagA, fx2TagB]) {
    expect(tag.bonus_type).toBe('tagged_together')
    expect(tag.bonus_points).toBe(20 + 120) // together_bonus + segment_bonus (seed_e2e.py)
  }

  await contextA.close()
  await contextB.close()
})
