import { openDB } from 'idb'

// architecture.md §9 — local client-side state. `locations_cache` uses an
// explicit fixed key (not a keyPath) since it always holds exactly one row:
// the last-fetched active-locations list.
const DB_NAME = 'baken'
const DB_VERSION = 1
const LOCATIONS_CACHE_KEY = 'active'
const MAX_LOG_ENTRIES = 200

let dbPromise = null

function getDb() {
  if (!dbPromise) {
    dbPromise = openDB(DB_NAME, DB_VERSION, {
      upgrade(db) {
        db.createObjectStore('pending_tags', { keyPath: 'client_tag_id' })
        db.createObjectStore('client_log', { keyPath: 'id', autoIncrement: true })
        db.createObjectStore('locations_cache')
      },
    })
  }
  return dbPromise
}

export async function getAllPendingTags() {
  return (await getDb()).getAll('pending_tags')
}

export async function putPendingTag(tag) {
  return (await getDb()).put('pending_tags', tag)
}

export async function deletePendingTag(clientTagId) {
  return (await getDb()).delete('pending_tags', clientTagId)
}

export async function patchPendingTag(clientTagId, patch) {
  const db = await getDb()
  const existing = await db.get('pending_tags', clientTagId)
  if (!existing) return null
  const updated = { ...existing, ...patch }
  await db.put('pending_tags', updated)
  return updated
}

export async function getCachedLocations() {
  return (await getDb()).get('locations_cache', LOCATIONS_CACHE_KEY)
}

export async function setCachedLocations(list) {
  return (await getDb()).put('locations_cache', list, LOCATIONS_CACHE_KEY)
}

export async function addLogEntry(entry) {
  const db = await getDb()
  await db.add('client_log', entry)
  await rotateLogEntries(db)
}

// Cap and rotate (architecture.md §11): keep only the most recent MAX_LOG_ENTRIES.
async function rotateLogEntries(db) {
  const count = await db.count('client_log')
  let excess = count - MAX_LOG_ENTRIES
  if (excess <= 0) return
  const tx = db.transaction('client_log', 'readwrite')
  let cursor = await tx.store.openCursor()
  while (cursor && excess > 0) {
    await cursor.delete()
    excess -= 1
    cursor = await cursor.continue()
  }
  await tx.done
}

export async function getAllLogEntries() {
  return (await getDb()).getAll('client_log')
}
