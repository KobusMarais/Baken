<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { useAuthStore } from '../stores/auth'
import { useLocationsStore } from '../stores/locations'
import { usePendingTagsStore } from '../stores/pendingTags'
import { matchLocation } from '../lib/matchLocation'
import { logEvent } from '../lib/clientLog'
import { syncPendingTags, onSyncResults } from '../lib/sync'

const auth = useAuthStore()
const locations = useLocationsStore()
const pendingTags = usePendingTagsStore()

// GPS status line (ui-ux.md §6.5) reflects the live watchPosition state, separate
// from the fresh one-shot read taken at tap time below.
const gpsStatus = ref('acquiring') // 'acquiring' | 'locked' | 'denied'
const gpsAccuracy = ref(null)
let watchId = null

function startWatch() {
  if (!('geolocation' in navigator)) {
    gpsStatus.value = 'denied'
    return
  }
  gpsStatus.value = 'acquiring'
  watchId = navigator.geolocation.watchPosition(
    (pos) => {
      gpsStatus.value = 'locked'
      gpsAccuracy.value = Math.round(pos.coords.accuracy)
    },
    (err) => {
      if (err.code === err.PERMISSION_DENIED) gpsStatus.value = 'denied'
      // TIMEOUT / POSITION_UNAVAILABLE: keep showing "acquiring" — watchPosition keeps retrying.
    },
    { enableHighAccuracy: true, maximumAge: 10000, timeout: 20000 },
  )
}

const isOnline = ref(navigator.onLine)
function updateOnline() {
  isOnline.value = navigator.onLine
}

let unsubscribeSync = null

onMounted(() => {
  startWatch()
  window.addEventListener('online', updateOnline)
  window.addEventListener('offline', updateOnline)
  unsubscribeSync = onSyncResults((results) => {
    if (!tapResult.value?.clientTagId) return
    const match = results.find((r) => r.client_tag_id === tapResult.value.clientTagId)
    if (match) applySyncResult(match)
  })
})

onUnmounted(() => {
  if (watchId !== null) navigator.geolocation.clearWatch(watchId)
  window.removeEventListener('online', updateOnline)
  window.removeEventListener('offline', updateOnline)
  unsubscribeSync?.()
})

const noCacheGuard = () => locations.ready && locations.items.length === 0 && !isOnline.value

const tapping = ref(false)
const tapResult = ref(null)

function getPositionOnce(options) {
  return new Promise((resolve, reject) => {
    navigator.geolocation.getCurrentPosition(resolve, reject, options)
  })
}

async function onTap() {
  if (noCacheGuard() || tapping.value) return
  tapping.value = true
  try {
    let pos
    try {
      pos = await getPositionOnce({ enableHighAccuracy: true, timeout: 15000, maximumAge: 5000 })
    } catch (err) {
      if (err.code === err.PERMISSION_DENIED) {
        await logEvent('gps', 'permission_denied')
        tapResult.value = {
          kind: 'error',
          title: 'Location access is off.',
          body: 'Baken needs your location to tag a beacon. Turn it on for this site, then tap again.',
          showEnableHelp: true,
        }
      } else {
        await logEvent('gps', 'timeout', { code: err.code })
        tapResult.value = {
          kind: 'pending',
          title: 'Still finding you.',
          body: "Couldn't get a GPS fix yet — common under trees or cliffs. Hold still a moment, or move to open sky, then tap again.",
        }
      }
      return
    }

    const lat = pos.coords.latitude
    const lon = pos.coords.longitude
    const accuracy = Math.round(pos.coords.accuracy)
    await logEvent('gps', 'success', { accuracy })

    const { location, distanceM } = matchLocation(lat, lon, locations.items)
    await logEvent('match', location ? 'matched' : 'no_match', {
      locationId: location?.id ?? null,
      distanceM: distanceM !== null ? Math.round(distanceM) : null,
    })

    if (!location) {
      tapResult.value = {
        kind: 'error',
        title: 'No beacon here.',
        body: `You're roughly ${Math.round(distanceM)} m from the nearest tracked location. Move closer and tap again.`,
      }
      return
    }

    const clientTagId = crypto.randomUUID()
    const capturedAt = new Date().toISOString()
    await pendingTags.enqueue({
      client_tag_id: clientTagId,
      location_id: location.id,
      location_name: location.name,
      captured_at: capturedAt,
      latitude: lat,
      longitude: lon,
      accuracy,
      sync_attempts: 0,
      last_attempt_at: null,
    })
    await logEvent('queue', 'enqueued', { clientTagId, locationId: location.id })

    tapResult.value = {
      kind: 'success',
      clientTagId,
      title: 'Beacon planted.',
      body: `Matched: ${location.name}.`,
      pointsLine: 'Points apply once synced.',
      pill: 'pending',
    }

    syncPendingTags({ pendingTagsStore: pendingTags, token: auth.token })
  } finally {
    tapping.value = false
  }
}

function applySyncResult(result) {
  if (result.status === 'rejected') {
    tapResult.value = {
      ...tapResult.value,
      kind: 'error',
      title: 'Sync failed — will retry.',
      body: result.error?.message ?? 'This tag stays queued and will retry automatically.',
      pill: undefined,
    }
    return
  }

  if (result.scored === false) {
    tapResult.value = {
      ...tapResult.value,
      kind: 'success-muted',
      title: 'Already tagged this week.',
      body: `You've already scored ${result.location.name} this week. Tagged again — but no extra points until next week.`,
      pointsLine: '+0 pts',
      pill: 'synced',
    }
    return
  }

  const bonusNote =
    result.bonus_type === 'segment'
      ? ' — segment bonus unlocks once both ends are tagged'
      : result.bonus_type === 'riddle'
        ? ' — riddle bonus applies once synced'
        : ''
  tapResult.value = {
    ...tapResult.value,
    kind: 'success',
    pointsLine: `+${result.base_points + result.bonus_points} pts${bonusNote}`,
    pill: 'synced',
  }
}
</script>

<template>
  <div class="screen">
    <p class="eyebrow">Tag</p>
    <h1>Plant your beacon</h1>

    <div class="gps-line">
      <span class="dot" :class="`dot--${gpsStatus}`" aria-hidden="true"></span>
      <span v-if="gpsStatus === 'acquiring'">Getting GPS fix…</span>
      <span v-else-if="gpsStatus === 'locked'">GPS locked · ±{{ gpsAccuracy }}m accuracy</span>
      <span v-else>Location permission needed</span>
    </div>

    <button
      type="button"
      class="tag-ring"
      :disabled="noCacheGuard() || tapping"
      @click="onTap"
    >
      {{ tapping ? 'Checking…' : 'Tap to tag' }}
    </button>

    <p v-if="noCacheGuard()" class="hint hint--warning">
      Locations not ready — connect once to download them.
    </p>
    <p v-else class="hint">
      Captures your GPS position and the current time — works even with no signal. Checked
      against a 100 m radius.
    </p>

    <div v-if="tapResult" class="result-card" :class="`result-card--${tapResult.kind}`">
      <p class="result-title">{{ tapResult.title }}</p>
      <p class="result-body">{{ tapResult.body }}</p>
      <button
        v-if="tapResult.showEnableHelp"
        type="button"
        class="enable-help"
        @click="startWatch"
      >
        Try again
      </button>
      <div v-if="tapResult.pointsLine" class="result-points-row">
        <span class="result-points">{{ tapResult.pointsLine }}</span>
        <span v-if="tapResult.pill" class="pill" :class="`pill--${tapResult.pill}`">
          {{ tapResult.pill === 'pending' ? 'Pending' : 'Synced' }}
        </span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.screen {
  flex: 1;
  padding: 20px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  text-align: center;
}

.gps-line {
  display: flex;
  align-items: center;
  gap: 8px;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-soft);
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.dot--acquiring {
  background: var(--gold);
}

.dot--locked {
  background: var(--success);
}

.dot--denied {
  background: var(--error);
}

.tag-ring {
  width: 200px;
  height: 200px;
  border-radius: 50%;
  background: var(--forest);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
  font-size: 16px;
  border: none;
  box-shadow: var(--shadow-raised);
  cursor: pointer;
}

.tag-ring:disabled {
  background: var(--line);
  color: var(--ink-soft);
  cursor: default;
  box-shadow: none;
}

.hint {
  color: var(--ink-soft);
  max-width: 320px;
}

.hint--warning {
  color: var(--error);
}

.result-card {
  width: 100%;
  border-radius: var(--radius);
  padding: 16px;
  text-align: left;
  display: flex;
  flex-direction: column;
  gap: 6px;
  box-shadow: var(--shadow-soft);
}

.result-card--success {
  background: var(--bg-card);
  border-left: 4px solid var(--success);
}

.result-card--success-muted {
  background: var(--bg-card);
  border-left: 4px solid var(--line);
}

.result-card--error {
  background: var(--error-pale);
  border-left: 4px solid var(--error);
}

.result-card--pending {
  background: var(--gold-pale);
  border-left: 4px solid var(--gold);
}

.result-title {
  font-weight: 600;
  color: var(--ink);
}

.result-body {
  color: var(--ink-soft);
  font-size: 14px;
}

.enable-help {
  align-self: flex-start;
  border: 1px solid var(--line);
  background: transparent;
  border-radius: var(--radius-input);
  padding: 8px 14px;
  font-weight: 600;
  color: var(--forest);
  cursor: pointer;
}

.result-points-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 4px;
}

.result-points {
  font-family: var(--font-mono);
  font-weight: 600;
}

.pill {
  font-size: 11px;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: var(--radius-pill);
}

.pill--pending {
  background: var(--gold-pale);
  color: #8a5f0e;
}

.pill--synced {
  background: var(--success);
  color: #fff;
}
</style>
