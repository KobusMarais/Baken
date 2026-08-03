<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useAuthStore } from '../../stores/auth'
import { api } from '../../lib/api'
import { useToast } from '../../lib/useToast'
import { formatDayTime } from '../../lib/format'
import TextField from '../../components/TextField.vue'
import CtaButton from '../../components/CtaButton.vue'
import Toast from '../../components/Toast.vue'

const auth = useAuthStore()
const { message: toastMessage, show: showToast } = useToast()

const loading = ref(true)
const error = ref('')
const versions = ref([]) // ordered by effective_from desc — may include future-scheduled ones

// The row currently in effect: the most recent version whose effective_from has passed.
const currentEffective = computed(() => {
  const now = new Date()
  return versions.value.find((v) => new Date(v.effective_from) <= now) ?? null
})

function defaultEffectiveFromLocal() {
  const d = new Date()
  d.setSeconds(0, 0)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

const form = reactive({
  basePoints: '',
  riddleMultiplier: '',
  togetherBonus: '',
  segmentBonus: '',
  effectiveFrom: defaultEffectiveFromLocal(),
})
const fieldErrors = reactive({
  basePoints: '',
  riddleMultiplier: '',
  togetherBonus: '',
  segmentBonus: '',
  effectiveFrom: '',
})
const saving = ref(false)

function clearFieldErrors() {
  fieldErrors.basePoints = ''
  fieldErrors.riddleMultiplier = ''
  fieldErrors.togetherBonus = ''
  fieldErrors.segmentBonus = ''
  fieldErrors.effectiveFrom = ''
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    versions.value = await api.adminScoringConfig(auth.token)
    if (currentEffective.value) {
      form.basePoints = String(currentEffective.value.base_points)
      form.riddleMultiplier = String(currentEffective.value.riddle_multiplier)
      form.togetherBonus = String(currentEffective.value.together_bonus)
      form.segmentBonus = String(currentEffective.value.segment_bonus)
    }
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}
onMounted(load)

function validate() {
  const base = Number(form.basePoints)
  if (form.basePoints === '' || Number.isNaN(base) || base < 0) {
    return { field: 'basePoints', message: 'Base points must be 0 or more.' }
  }
  const mult = Number(form.riddleMultiplier)
  if (form.riddleMultiplier === '' || Number.isNaN(mult) || mult < 1) {
    return { field: 'riddleMultiplier', message: 'Riddle multiplier must be at least 1.' }
  }
  const together = Number(form.togetherBonus)
  if (form.togetherBonus === '' || Number.isNaN(together) || together < 0) {
    return { field: 'togetherBonus', message: 'Together bonus must be 0 or more.' }
  }
  const segment = Number(form.segmentBonus)
  if (form.segmentBonus === '' || Number.isNaN(segment) || segment < 0) {
    return { field: 'segmentBonus', message: 'Segment bonus must be 0 or more.' }
  }
  if (!form.effectiveFrom) return { field: 'effectiveFrom', message: 'Effective-from is required.' }
  return null
}

async function onSave() {
  clearFieldErrors()
  error.value = ''

  const invalid = validate()
  if (invalid) {
    fieldErrors[invalid.field] = invalid.message
    return
  }

  saving.value = true
  try {
    await api.adminCreateScoringConfig(
      {
        base_points: Number(form.basePoints),
        riddle_multiplier: Number(form.riddleMultiplier),
        together_bonus: Number(form.togetherBonus),
        segment_bonus: Number(form.segmentBonus),
        effective_from: new Date(form.effectiveFrom).toISOString(),
      },
      auth.token,
    )
    showToast('New scoring version saved.')
    form.effectiveFrom = defaultEffectiveFromLocal()
    await load()
  } catch (err) {
    if (err.code === 'INVALID_EFFECTIVE_FROM') {
      fieldErrors.effectiveFrom =
        "Effective-from can't be in the past — that would rewrite already-scored tags."
    } else {
      error.value = err.message
    }
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="panel">
    <div v-if="loading" class="card skeleton" aria-hidden="true"></div>

    <template v-else>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>

      <section class="card">
        <p class="eyebrow">Current effective values</p>
        <template v-if="currentEffective">
          <div class="stat-row">
            <div class="stat-chip">
              <span class="stat-value">{{ currentEffective.base_points }}</span>
              <span class="stat-caption">Base pts</span>
            </div>
            <div class="stat-chip">
              <span class="stat-value">×{{ currentEffective.riddle_multiplier }}</span>
              <span class="stat-caption">Riddle mult.</span>
            </div>
            <div class="stat-chip">
              <span class="stat-value">{{ currentEffective.together_bonus }}</span>
              <span class="stat-caption">Together bonus</span>
            </div>
            <div class="stat-chip">
              <span class="stat-value">{{ currentEffective.segment_bonus }}</span>
              <span class="stat-caption">Segment bonus</span>
            </div>
          </div>
        </template>
        <p v-else class="hint">No scoring config in effect yet.</p>
      </section>

      <section>
        <p class="eyebrow">Version history</p>
        <ul class="list">
          <li v-for="v in versions" :key="v.id" class="list-item">
            <span class="list-main">
              <span class="list-name">
                {{ v.base_points }} pts · ×{{ v.riddle_multiplier }} · together {{ v.together_bonus }}
                · segment {{ v.segment_bonus }}
              </span>
              <span class="list-time">Effective from {{ formatDayTime(v.effective_from) }}</span>
            </span>
          </li>
        </ul>
      </section>

      <form class="add-form" @submit.prevent="onSave">
        <p class="eyebrow">Append a new version</p>
        <p class="hint">New versions only affect tags captured on or after their effective date.</p>

        <TextField v-model="form.basePoints" label="Base points" :error="fieldErrors.basePoints" />
        <TextField
          v-model="form.riddleMultiplier"
          label="Riddle multiplier"
          :error="fieldErrors.riddleMultiplier"
        />
        <TextField
          v-model="form.togetherBonus"
          label="Together bonus"
          :error="fieldErrors.togetherBonus"
        />
        <TextField
          v-model="form.segmentBonus"
          label="Segment bonus"
          :error="fieldErrors.segmentBonus"
        />

        <label class="admin-field">
          <span class="admin-field-label">Effective from</span>
          <input v-model="form.effectiveFrom" type="datetime-local" class="admin-input" />
          <span v-if="fieldErrors.effectiveFrom" class="admin-field-error">
            {{ fieldErrors.effectiveFrom }}
          </span>
        </label>

        <CtaButton type="submit" :loading="saving">Save new version</CtaButton>
      </form>
    </template>

    <Toast :message="toastMessage" />
  </div>
</template>

<style scoped>
.panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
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
  height: 200px;
  background: var(--line);
  opacity: 0.5;
}

.form-error {
  font-size: 13px;
  color: var(--error);
}

.hint {
  color: var(--ink-soft);
  font-size: 13px;
}

.stat-row {
  display: flex;
  gap: 8px;
}

.stat-chip {
  flex: 1;
  background: var(--bg-page);
  border-radius: var(--radius);
  padding: 10px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.stat-value {
  font-family: var(--font-mono);
  font-size: 16px;
  font-weight: 600;
  color: var(--forest-deep);
}

.stat-caption {
  font-size: 10px;
  color: var(--ink-soft);
  text-align: center;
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
  background: var(--bg-card);
  border-radius: var(--radius);
  padding: 10px 12px;
  box-shadow: var(--shadow-soft);
}

.list-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.list-name {
  font-size: 13px;
}

.list-time {
  font-size: 12px;
  color: var(--ink-soft);
}

.add-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
  border-top: 1px solid var(--line);
  padding-top: 16px;
}
</style>
