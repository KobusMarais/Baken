<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { usePendingTagsStore } from '../stores/pendingTags'
import { api } from '../lib/api'
import { formatDayTime, formatMonthYear, formatTime, initials } from '../lib/format'
import { getRecentLogs, formatLogEntry, logsAsText } from '../lib/clientLog'
import { syncPendingTags } from '../lib/sync'
import CtaButton from '../components/CtaButton.vue'

const auth = useAuthStore()
const pendingTags = usePendingTagsStore()
const router = useRouter()

const loading = ref(true)
const error = ref('')
const syncedTags = ref([])
const stats = ref({ pointsThisWeek: 0, pointsAllTime: 0, weeklyRank: null })
const debugLogs = ref([])
const syncing = ref(false)
const copyLabel = ref('Copy as text')

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [tagsData, weekBoard, allTimeBoard] = await Promise.all([
      api.tagsMe(auth.token),
      api.leaderboard('week', auth.token),
      api.leaderboard('all_time', auth.token),
    ])
    syncedTags.value = tagsData
    stats.value = {
      pointsThisWeek: weekBoard.me.points,
      pointsAllTime: allTimeBoard.me.points,
      weeklyRank: weekBoard.me.rank,
    }
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

onMounted(load)
onMounted(loadDebugLogs)

async function loadDebugLogs() {
  debugLogs.value = await getRecentLogs()
}

async function syncNow() {
  syncing.value = true
  try {
    await syncPendingTags({ pendingTagsStore: pendingTags, token: auth.token })
    await Promise.all([load(), loadDebugLogs()])
  } finally {
    syncing.value = false
  }
}

async function copyDebugLog() {
  const text = await logsAsText()
  try {
    await navigator.clipboard.writeText(text)
    copyLabel.value = 'Copied!'
  } catch {
    copyLabel.value = "Couldn't copy"
  }
  setTimeout(() => {
    copyLabel.value = 'Copy as text'
  }, 2000)
}

function logOut() {
  auth.clearSession()
  router.push({ name: 'welcome' })
}
</script>

<template>
  <div class="screen">
    <header class="header">
      <span class="avatar">{{ initials(auth.user?.display_name) }}</span>
      <div>
        <h1>{{ auth.user?.display_name }}</h1>
        <p class="hint">
          Member since {{ auth.user ? formatMonthYear(auth.user.created_at) : '—' }}
          · {{ syncedTags.length }} location{{ syncedTags.length === 1 ? '' : 's' }} tagged
        </p>
      </div>
    </header>

    <div v-if="loading" class="card skeleton" aria-hidden="true"></div>

    <div v-else-if="error" class="card">
      <p class="hint">{{ error }}</p>
      <CtaButton variant="secondary" @click="load">Try again</CtaButton>
    </div>

    <template v-else>
      <div class="stat-row">
        <div class="stat-chip">
          <span class="stat-value">{{ stats.pointsThisWeek }}</span>
          <span class="stat-caption">This week</span>
        </div>
        <div class="stat-chip">
          <span class="stat-value">{{ stats.pointsAllTime }}</span>
          <span class="stat-caption">All-time pts</span>
        </div>
        <div class="stat-chip">
          <span class="stat-value">{{ stats.weeklyRank ?? '—' }}</span>
          <span class="stat-caption">Rank</span>
        </div>
      </div>

      <section>
        <p class="eyebrow">Synced</p>
        <p v-if="syncedTags.length === 0" class="hint">No synced tags yet.</p>
        <ul v-else class="list">
          <li v-for="tag in syncedTags" :key="tag.id" class="list-item">
            <span class="check" aria-hidden="true">✓</span>
            <span class="list-main">
              <span class="list-name">{{ tag.location.name }}</span>
              <span class="list-time">{{ formatDayTime(tag.captured_at) }}</span>
            </span>
            <span class="list-points">+{{ tag.base_points + tag.bonus_points }}</span>
          </li>
        </ul>
      </section>
    </template>

    <!-- Purely local (pendingTags queue, client_log) — always shown, independent of
         whether the network-backed stats/synced load above succeeded, so this still
         works offline (build-plan.md Phase 10 checkpoint). -->
    <section>
      <p class="eyebrow">Pending sync</p>
      <p v-if="pendingTags.count === 0" class="hint">Nothing waiting to sync.</p>
      <template v-else>
        <ul class="list">
          <li v-for="tag in pendingTags.queue" :key="tag.client_tag_id" class="list-item">
            <span class="clock" aria-hidden="true">⏱</span>
            <span class="list-main">
              <span class="list-name">{{ tag.location_name }}</span>
              <span class="list-time">Captured {{ formatTime(tag.captured_at) }} · queued</span>
            </span>
            <span class="list-points">—</span>
          </li>
        </ul>
        <p class="hint">Will upload once you're back in signal.</p>
        <CtaButton variant="secondary" :loading="syncing" @click="syncNow">Sync now</CtaButton>
      </template>
    </section>

    <details class="debug-log" @toggle="loadDebugLogs">
      <summary>Debug log — the last things the app did on this phone.</summary>
      <p v-if="debugLogs.length === 0" class="hint">Nothing logged yet.</p>
      <template v-else>
        <ul class="log-list">
          <li v-for="entry in debugLogs" :key="entry.id" class="log-item">
            {{ formatLogEntry(entry) }}
          </li>
        </ul>
        <button type="button" class="copy-log" @click="copyDebugLog">{{ copyLabel }}</button>
      </template>
    </details>

    <button type="button" class="logout" @click="logOut">Log out</button>
  </div>
</template>

<style scoped>
.screen {
  flex: 1;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.avatar {
  width: 48px;
  height: 48px;
  border-radius: var(--radius-pill);
  background: var(--stone-pale);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
  color: var(--forest-deep);
  flex-shrink: 0;
}

.hint {
  color: var(--ink-soft);
  font-size: 13px;
}

.card {
  background: var(--bg-card);
  border-radius: var(--radius);
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.skeleton {
  height: 80px;
  background: var(--line);
  opacity: 0.5;
}

.stat-row {
  display: flex;
  gap: 8px;
}

.stat-chip {
  flex: 1;
  background: var(--bg-card);
  border-radius: var(--radius);
  padding: 12px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  box-shadow: var(--shadow-soft);
}

.stat-value {
  font-family: var(--font-mono);
  font-size: 18px;
  font-weight: 600;
  color: var(--forest-deep);
}

.stat-caption {
  font-size: 11px;
  color: var(--ink-soft);
}

.list {
  list-style: none;
  padding: 0;
  margin: 8px 0 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.list-item {
  display: flex;
  align-items: center;
  gap: 10px;
  background: var(--bg-card);
  border-radius: var(--radius);
  padding: 10px 12px;
  box-shadow: var(--shadow-soft);
}

.check {
  color: var(--success);
}

.clock {
  color: var(--gold);
}

.list-main {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.list-name {
  font-weight: 500;
}

.list-time {
  font-size: 12px;
  color: var(--ink-soft);
}

.list-points {
  font-family: var(--font-mono);
  font-weight: 600;
}

.debug-log summary {
  font-size: 13px;
  color: var(--ink-soft);
  cursor: pointer;
}

.log-list {
  list-style: none;
  padding: 0;
  margin: 10px 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 240px;
  overflow-y: auto;
}

.log-item {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-soft);
  word-break: break-word;
}

.copy-log {
  border: 1px solid var(--line);
  background: var(--bg-card);
  border-radius: var(--radius-input);
  padding: 8px 14px;
  font-weight: 600;
  color: var(--forest);
  cursor: pointer;
}

.logout {
  align-self: flex-start;
  border: 1px solid var(--line);
  background: var(--bg-card);
  border-radius: var(--radius);
  padding: 10px 16px;
  color: var(--error);
  font-weight: 600;
}
</style>
