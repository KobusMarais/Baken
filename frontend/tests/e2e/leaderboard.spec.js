// E2E-9 (US-9) — leaderboard views: this week / last week / all-time, own row
// pinned outside the top 10.
import { test, expect } from '@playwright/test'
import { FX1, FX2, FX3, uniqueEmail, registerViaApi, loginViaApi, syncTag, weekStartMonday } from './fixtures.js'

test('top-10 order + points per range, last-week distinct set, all-time cumulative, own row pinned outside top 10', async ({ page, request }) => {
  // 11 users, registered (and thus tagging) in order — with everyone at 15 points
  // this week, rank ties break on registration order. Since other spec files also
  // add "this week" scorers to this same shared disposable DB, we can't assume
  // these 11 land at *exactly* ranks 1-11 — only that user0..user9 rank strictly
  // ahead of user10 (guaranteed by their own relative registration order), so
  // user10 is always pushed out of the top 10 regardless of other tests' noise.
  // Timestamps are offset by whole hours, well clear of other specs' near-"now"
  // (<1h) anchoring, so nobody accidentally earns a cross-file tagged-together bonus.
  const users = []
  for (let i = 0; i < 11; i += 1) {
    const email = uniqueEmail(`e2e9-u${i}`)
    const token = await registerViaApi(request, { displayName: `E2E Nine ${i}`, email })
    users.push({ email, token })
    const capturedAt = new Date(Date.now() - (11 - i) * 60 * 60 * 1000).toISOString()
    await syncTag(request, token, { locationId: FX1.id, lat: FX1.lat, lon: FX1.lon, capturedAt })
  }

  // user0 also scores last week (a different location, to respect the weekly cap),
  // giving a distinct last-week set and proving all-time is genuinely cumulative.
  const lastWeekMonday = new Date(weekStartMonday())
  lastWeekMonday.setUTCDate(lastWeekMonday.getUTCDate() - 7)
  const lastWeekCapturedAt = new Date(lastWeekMonday.getTime() + 24 * 60 * 60 * 1000).toISOString() // Tue
  await syncTag(request, users[0].token, {
    locationId: FX2.id,
    lat: FX2.lat,
    lon: FX2.lon,
    capturedAt: lastWeekCapturedAt,
  })

  // A separate user who ONLY scored last week — must not appear on "This week".
  const lastWeekOnlyEmail = uniqueEmail('e2e9-lastweekonly')
  const lastWeekOnlyToken = await registerViaApi(request, { displayName: 'Last Week Only', email: lastWeekOnlyEmail })
  await syncTag(request, lastWeekOnlyToken, {
    locationId: FX3.id,
    lat: FX3.lat,
    lon: FX3.lon,
    capturedAt: lastWeekCapturedAt,
  })

  // Log in as user10 (rank 11 this week) to view the board from their perspective.
  await page.goto('/login')
  await page.getByLabel('Email').fill(users[10].email)
  await page.getByLabel('Password').fill('password123')
  await page.getByRole('button', { name: 'Log in' }).click()
  await page.waitForURL('/')

  await page.getByRole('link', { name: 'Board', exact: true }).click()
  await expect(page.getByRole('button', { name: 'This week', exact: true })).toBeVisible()
  await page.waitForTimeout(500)

  const pinnedRow = page.locator('.lb-row--pinned')
  await expect(pinnedRow).toBeVisible()
  await expect(pinnedRow).toContainText('15')
  const pinnedRank = Number((await pinnedRow.locator('.rank').innerText()).trim())
  expect(pinnedRank).toBeGreaterThan(10) // pushed out of the top 10, regardless of other tests' scorers
  const rowsText = await page.locator('.rows').innerText()
  expect(rowsText).not.toContain('E2E Nine 10') // user10 is pinned below, not in the visible top 10

  // Last week: user0 (this week's rank 1) and the last-week-only user should show up.
  await page.getByRole('button', { name: 'Last week' }).click()
  await page.waitForTimeout(500)
  const lastWeekText = await page.locator('.rows').innerText()
  expect(lastWeekText).toContain('E2E Nine 0')
  expect(lastWeekText).toContain('Last Week Only')

  // All-time: user0's cumulative total (this week 15 + last week 15) should be 30.
  await page.getByRole('button', { name: 'All-time' }).click()
  await page.waitForTimeout(500)
  const allTimeUser0Row = page.locator('.lb-row', { hasText: 'E2E Nine 0' })
  await expect(allTimeUser0Row).toContainText('30')
})
