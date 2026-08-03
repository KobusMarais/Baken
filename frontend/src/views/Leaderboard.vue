<script setup>
import { onMounted, ref, watch } from 'vue'
import { useAuthStore } from '../stores/auth'
import { api } from '../lib/api'
import CtaButton from '../components/CtaButton.vue'
import LeaderboardRow from '../components/LeaderboardRow.vue'

const auth = useAuthStore()

const ranges = [
  { value: 'week', label: 'This week' },
  { value: 'last_week', label: 'Last week' },
  { value: 'all_time', label: 'All-time' },
]
const rangeLabels = { week: 'this week', last_week: 'last week', all_time: 'all-time' }

const activeRange = ref('week')
const loading = ref(true)
const error = ref('')
const board = ref(null)

async function load() {
  loading.value = true
  error.value = ''
  try {
    board.value = await api.leaderboard(activeRange.value, auth.token)
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

onMounted(load)
watch(activeRange, load)

function isMe(row) {
  return board.value?.me?.user_id === row.user_id
}
</script>

<template>
  <div class="screen">
    <p class="eyebrow">Leaderboard</p>
    <h1>Standings</h1>

    <div class="segmented">
      <button
        v-for="range in ranges"
        :key="range.value"
        type="button"
        :class="{ active: activeRange === range.value }"
        @click="activeRange = range.value"
      >
        {{ range.label }}
      </button>
    </div>

    <div v-if="loading" class="rows" aria-hidden="true">
      <div v-for="i in 6" :key="i" class="lb-row skeleton-row"></div>
    </div>

    <div v-else-if="error" class="card">
      <p class="hint">{{ error }}</p>
      <CtaButton variant="secondary" @click="load">Try again</CtaButton>
    </div>

    <template v-else>
      <!-- The backend always includes "me" in `top`, even at 0 points, so an empty
           array never actually occurs — "nobody has scored yet" is what every row
           reading 0 points means. -->
      <p v-if="board.top.every((row) => row.points === 0)" class="hint">
        No tags yet {{ rangeLabels[activeRange] }}. Be the first — go tag a beacon.
      </p>

      <div v-else class="rows">
        <LeaderboardRow
          v-for="row in board.top"
          :key="row.user_id"
          :row="row"
          :is-me="isMe(row)"
        />
      </div>

      <LeaderboardRow
        v-if="board.me.rank > 10"
        :row="board.me"
        is-me
        class="lb-row--pinned"
      />

      <p v-if="board.eventually_consistent" class="footnote">
        Scores can still change as tags sync in.
      </p>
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

.segmented {
  display: flex;
  background: var(--bg-card);
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  padding: 4px;
}

.segmented button {
  flex: 1;
  border: none;
  background: transparent;
  padding: 8px 12px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-soft);
}

.segmented button.active {
  background: var(--forest);
  color: #fff;
}

.hint {
  color: var(--ink-soft);
}

.card {
  background: var(--bg-card);
  border-radius: var(--radius);
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.rows {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.lb-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: var(--radius);
}

.lb-row--pinned {
  margin-top: 4px;
  border-top: 1px dashed var(--line);
  padding-top: 12px;
}

.skeleton-row {
  height: 44px;
  background: var(--line);
  opacity: 0.5;
}

.footnote {
  font-size: 12px;
  color: var(--ink-soft);
}
</style>
