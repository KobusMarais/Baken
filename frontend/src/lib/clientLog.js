// architecture.md §11 — client-side log. Wraps every GPS attempt, match result,
// queue write, sync attempt, and uncaught error so a trace survives the trail.
import { addLogEntry, getAllLogEntries } from './idb'

export async function logEvent(category, outcome, context = {}) {
  await addLogEntry({ timestamp: new Date().toISOString(), category, outcome, context })
}

export async function getRecentLogs(limit = 200) {
  const all = await getAllLogEntries()
  return all.slice(-limit).reverse() // most-recent first
}

export function formatLogEntry(entry) {
  const time = new Date(entry.timestamp).toLocaleString('en-ZA')
  const contextKeys = Object.keys(entry.context ?? {})
  const contextText = contextKeys.length ? ` — ${JSON.stringify(entry.context)}` : ''
  return `[${time}] ${entry.category}: ${entry.outcome}${contextText}`
}

export async function logsAsText() {
  const logs = await getRecentLogs()
  if (logs.length === 0) return 'Nothing logged yet.'
  return logs.map(formatLogEntry).join('\n')
}
