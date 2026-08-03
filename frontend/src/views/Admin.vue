<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import MissionEditor from './admin/MissionEditor.vue'
import LocationManager from './admin/LocationManager.vue'
import ScoringConfigPanel from './admin/ScoringConfigPanel.vue'

const tabs = [
  { value: 'mission', label: 'Mission' },
  { value: 'locations', label: 'Locations' },
  { value: 'scoring', label: 'Scoring' },
]
const activeTab = ref('mission')
const router = useRouter()
</script>

<template>
  <div class="screen">
    <header class="header">
      <button type="button" class="back" aria-label="Back to Home" @click="router.push({ name: 'home' })">
        ←
      </button>
      <p class="eyebrow">Admin</p>
    </header>
    <div class="segmented">
      <button
        v-for="tab in tabs"
        :key="tab.value"
        type="button"
        :class="{ active: activeTab === tab.value }"
        @click="activeTab = tab.value"
      >
        {{ tab.label }}
      </button>
    </div>

    <MissionEditor v-if="activeTab === 'mission'" />
    <LocationManager v-else-if="activeTab === 'locations'" />
    <ScoringConfigPanel v-else-if="activeTab === 'scoring'" />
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

.header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.back {
  border: none;
  background: transparent;
  font-size: 20px;
  min-width: 44px;
  min-height: 44px;
  color: var(--forest);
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
</style>
