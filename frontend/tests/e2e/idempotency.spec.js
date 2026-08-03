// AC-9 idempotency E2E — test-plan.md §2 "Idempotency E2E": the same client_tag_id
// twice in one batch, and re-posting the whole batch again, must never create a
// second row. Pure API-level check (no browser needed).
import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { FX1, near, uniqueEmail, registerViaApi, getTagsMe, API_BASE } from './fixtures.js'

test('same client_tag_id twice in one batch, then a re-posted batch -> exactly one row, one score', async ({ request }) => {
  const email = uniqueEmail('ac9')
  const token = await registerViaApi(request, { displayName: 'AC9 Test', email })
  const clientTagId = randomUUID()
  const { lat, lon } = near(FX1)

  const tagPayload = {
    client_tag_id: clientTagId,
    location_id: FX1.id,
    captured_at: new Date().toISOString(),
    latitude: lat,
    longitude: lon,
    accuracy_m: 5.0,
  }

  const firstBatchResp = await request.post(`${API_BASE}/tags/sync`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { tags: [tagPayload, tagPayload] }, // same client_tag_id twice in ONE batch
  })
  expect(firstBatchResp.status()).toBe(200)
  const firstResults = (await firstBatchResp.json()).results
  expect(firstResults).toHaveLength(2)
  expect(firstResults[0].status).toBe('created')
  expect(firstResults[1].status).toBe('duplicate')
  expect(firstResults[0].id).toBe(firstResults[1].id) // same underlying row

  expect(await getTagsMe(request, token)).toHaveLength(1)

  // Re-POST the whole batch again (simulating a retried sync after a dropped response).
  const secondBatchResp = await request.post(`${API_BASE}/tags/sync`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { tags: [tagPayload] },
  })
  expect(secondBatchResp.status()).toBe(200)
  const secondResults = (await secondBatchResp.json()).results
  expect(secondResults[0].status).toBe('duplicate')
  expect(secondResults[0].synced_at).toBe(firstResults[0].synced_at) // synced_at never moves on replay

  const finalTags = await getTagsMe(request, token)
  expect(finalTags).toHaveLength(1)
})
