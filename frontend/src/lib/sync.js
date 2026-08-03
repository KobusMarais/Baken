// architecture.md §8 — sync triggers on foreground/online/manual "Sync now", never
// primarily on the Background Sync API (iOS Safari doesn't implement it).
import { api } from './api'
import { logEvent } from './clientLog'

let syncing = false
const listeners = new Set()

// Lets any mounted screen (e.g. Tag.vue, mid-sync-pill) react to results for a
// tag it's currently displaying, regardless of which trigger caused the sync.
export function onSyncResults(callback) {
  listeners.add(callback)
  return () => listeners.delete(callback)
}

function notifyListeners(results) {
  for (const callback of listeners) callback(results)
}

export async function syncPendingTags({ pendingTagsStore, token }) {
  if (syncing || !token || !navigator.onLine) return null
  const queue = pendingTagsStore.queue
  if (queue.length === 0) return null

  syncing = true
  await logEvent('sync', 'attempt', { count: queue.length })
  try {
    const tags = queue.map((tag) => ({
      client_tag_id: tag.client_tag_id,
      location_id: tag.location_id,
      captured_at: tag.captured_at,
      latitude: tag.latitude,
      longitude: tag.longitude,
      accuracy_m: tag.accuracy,
    }))
    const response = await api.tagsSync(tags, token)

    for (const result of response.results) {
      if (result.status === 'created' || result.status === 'duplicate') {
        await pendingTagsStore.remove(result.client_tag_id)
        await logEvent('sync', result.status, { clientTagId: result.client_tag_id })
      } else {
        await pendingTagsStore.touch(result.client_tag_id)
        await logEvent('sync', 'rejected', { clientTagId: result.client_tag_id, error: result.error })
      }
    }

    notifyListeners(response.results)
    return response.results
  } catch (err) {
    await logEvent('sync', 'failed', { message: err.message })
    return null
  } finally {
    syncing = false
  }
}
