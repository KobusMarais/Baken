import { createApp } from 'vue'
import { createPinia } from 'pinia'
import './style.css'
import App from './App.vue'
import router from './router'
import { useAuthStore } from './stores/auth'
import { useLocationsStore } from './stores/locations'
import { usePendingTagsStore } from './stores/pendingTags'
import { api } from './lib/api'
import { logEvent } from './lib/clientLog'
import { syncPendingTags } from './lib/sync'

const app = createApp(App)
app.use(createPinia())

const locations = useLocationsStore()
const pendingTags = usePendingTagsStore()

// Load cached locations + the offline queue before the router's first navigation,
// so guards and the Tag screen see real state instead of an empty flash.
await Promise.all([locations.hydrateFromCache(), pendingTags.hydrate()])

app.use(router)
app.mount('#app')

// architecture.md §8 — sync triggers on foreground/online, never primarily via
// Background Sync (iOS Safari doesn't implement it). Also refreshes the locations
// cache per architecture.md §9 ("refreshed on every foreground with connectivity").
function onConnectivityRestored() {
  const auth = useAuthStore()
  if (!auth.isAuthenticated) return
  api
    .locations(auth.token)
    .then((list) => locations.setLocations(list))
    .catch(() => {})
  syncPendingTags({ pendingTagsStore: pendingTags, token: auth.token })
}

document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && navigator.onLine) onConnectivityRestored()
})
window.addEventListener('online', onConnectivityRestored)

// architecture.md §11 — an uncaught error/rejection should still leave a trace.
window.addEventListener('error', (event) => {
  logEvent('error', 'window_error', {
    message: event.message,
    source: event.filename,
    line: event.lineno,
  })
})
window.addEventListener('unhandledrejection', (event) => {
  logEvent('error', 'unhandled_rejection', {
    message: String(event.reason?.message ?? event.reason),
  })
})
