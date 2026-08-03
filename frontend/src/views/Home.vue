<script setup>
import { onMounted, ref } from 'vue'
import { useAuthStore } from '../stores/auth'
import { useMissionStore } from '../stores/mission'
import { api } from '../lib/api'
import { formatDayTime } from '../lib/format'
import CtaButton from '../components/CtaButton.vue'

const auth = useAuthStore()
const mission = useMissionStore()

const loading = ref(true)
const error = ref('')
const stats = ref({ pointsThisWeek: 0, weeklyRank: null, locationsTagged: 0 })

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [missionData, leaderboardData, tagsData] = await Promise.all([
      api.currentMission(auth.token),
      api.leaderboard('week', auth.token),
      api.tagsMe(auth.token),
    ])
    mission.setCurrentMission(missionData)
    stats.value = {
      pointsThisWeek: leaderboardData.me.points,
      weeklyRank: leaderboardData.me.rank,
      locationsTagged: tagsData.length,
    }
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="screen">
    <header class="hero">
      <p class="eyebrow">Baken</p>
      <div class="hero-row">
        <h1>Welcome back{{ auth.user ? `, ${auth.user.display_name}` : '' }}</h1>
        <RouterLink v-if="auth.isAdmin" :to="{ name: 'admin' }" class="gear" aria-label="Admin">
          ⚙
        </RouterLink>
      </div>
    </header>

    <div v-if="loading" class="card skeleton" aria-hidden="true">
      <div class="skeleton-line skeleton-line--eyebrow"></div>
      <div class="skeleton-line skeleton-line--title"></div>
      <div class="skeleton-line skeleton-line--body"></div>
    </div>

    <div v-else-if="error" class="card">
      <p class="hint">{{ error }}</p>
      <CtaButton variant="secondary" @click="load">Try again</CtaButton>
    </div>

    <template v-else>
      <section class="card">
        <p class="eyebrow">This week's baken</p>
        <template v-if="mission.current">
          <span class="badge" :class="`badge--${mission.current.type}`">
            {{ mission.current.type === 'single' ? 'Single' : 'Segment' }}
          </span>
          <span class="bonus-tag">Bonus available</span>
          <h2>{{ mission.current.title }}</h2>
          <p class="riddle">{{ mission.current.riddle_text }}</p>
          <p class="meta">Ends {{ formatDayTime(mission.current.ends_at) }}</p>
        </template>
        <p v-else class="hint">
          No mission set this week. Tagging still earns base points — go plant a beacon.
        </p>
      </section>

      <div class="stat-row">
        <div class="stat-chip">
          <span class="stat-value">{{ stats.pointsThisWeek }}</span>
          <span class="stat-caption">Pts this week</span>
        </div>
        <div class="stat-chip">
          <span class="stat-value">{{ stats.weeklyRank ?? '—' }}</span>
          <span class="stat-caption">Weekly rank</span>
        </div>
        <div class="stat-chip">
          <span class="stat-value">{{ stats.locationsTagged }}</span>
          <span class="stat-caption">Locations tagged</span>
        </div>
      </div>

      <RouterLink :to="{ name: 'tag' }" class="cta-btn">Tag a location →</RouterLink>
    </template>
  </div>
</template>

<style scoped>
.screen {
  flex: 1;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.hero-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.gear {
  font-size: 20px;
  min-width: 44px;
  min-height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--forest);
  text-decoration: none;
}

.card {
  background: var(--bg-card);
  border-radius: var(--radius);
  padding: 16px;
  box-shadow: var(--shadow-soft);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.badge {
  align-self: flex-start;
  font-size: 11px;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: var(--radius-pill);
}

.badge--single {
  background: var(--sky-pale);
  color: #2e5a73;
}

.badge--segment {
  background: var(--gold-pale);
  color: #8a5f0e;
}

.bonus-tag {
  align-self: flex-start;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  color: #8a5f0e;
  background: var(--gold-pale);
  padding: 4px 10px;
  border-radius: var(--radius-pill);
}

.riddle {
  color: var(--ink);
}

.meta {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-soft);
}

.hint {
  color: var(--ink-soft);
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
  text-align: center;
}

.cta-btn {
  min-height: 52px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: var(--radius);
  background: var(--forest);
  color: #fff;
  font-weight: 600;
  text-decoration: none;
}

.skeleton-line {
  background: var(--line);
  border-radius: 8px;
  height: 14px;
}

.skeleton-line--eyebrow {
  width: 40%;
  height: 10px;
}

.skeleton-line--title {
  width: 70%;
  height: 20px;
}

.skeleton-line--body {
  width: 100%;
}
</style>
