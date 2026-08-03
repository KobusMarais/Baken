<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useAuthStore } from '../../stores/auth'
import { api } from '../../lib/api'
import { useToast } from '../../lib/useToast'
import TextField from '../../components/TextField.vue'
import CtaButton from '../../components/CtaButton.vue'
import Toast from '../../components/Toast.vue'

const auth = useAuthStore()
const { message: toastMessage, show: showToast } = useToast()

function mondayOf(dateLike) {
  const d = new Date(dateLike)
  const day = d.getDay() // 0 Sun .. 6 Sat
  const diff = (day === 0 ? -6 : 1) - day
  d.setDate(d.getDate() + diff)
  return d
}

function toISODate(date) {
  return date.toISOString().slice(0, 10)
}

function addDays(date, days) {
  const d = new Date(date)
  d.setDate(d.getDate() + days)
  return d
}

const locations = ref([])
const activeLocations = computed(() => locations.value.filter((l) => l.is_active))

const weekStart = ref('')
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const notFound = ref(false) // this week has no mission yet — a blank editor, not an error

const form = reactive({
  type: 'single',
  title: '',
  riddleText: '',
  targetLocationId: '',
  targetLocationId2: '',
})
const fieldErrors = reactive({
  title: '',
  riddleText: '',
  targetLocationId: '',
  targetLocationId2: '',
})

function clearFieldErrors() {
  fieldErrors.title = ''
  fieldErrors.riddleText = ''
  fieldErrors.targetLocationId = ''
  fieldErrors.targetLocationId2 = ''
}

function resetForm() {
  form.type = 'single'
  form.title = ''
  form.riddleText = ''
  form.targetLocationId = ''
  form.targetLocationId2 = ''
  clearFieldErrors()
}

// ui-ux.md §6.8 — defaults to the upcoming Monday with no mission, else the current
// week. Bounded scan (max ~3 months out) rather than an unbounded loop.
async function findDefaultWeek() {
  let candidate = mondayOf(new Date())
  for (let i = 0; i < 12; i += 1) {
    const iso = toISODate(candidate)
    try {
      await api.adminMission(iso, auth.token)
      candidate = addDays(candidate, 7)
    } catch (err) {
      if (err.code === 'MISSION_NOT_FOUND') return iso
      throw err
    }
  }
  return toISODate(candidate)
}

async function loadWeek(iso) {
  loading.value = true
  error.value = ''
  notFound.value = false
  try {
    const mission = await api.adminMission(iso, auth.token)
    form.type = mission.type
    form.title = mission.title
    form.riddleText = mission.riddle_text
    form.targetLocationId = mission.target_location_id
    form.targetLocationId2 = mission.target_location_id_2 ?? ''
  } catch (err) {
    if (err.code === 'MISSION_NOT_FOUND') {
      notFound.value = true
      resetForm()
    } else {
      error.value = err.message
    }
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  try {
    locations.value = await api.adminLocations(auth.token)
  } catch (err) {
    error.value = err.message
  }
  try {
    weekStart.value = await findDefaultWeek()
    await loadWeek(weekStart.value)
  } catch (err) {
    error.value = err.message
    loading.value = false
  }
})

function onWeekInputChange(rawValue) {
  if (!rawValue) return
  const iso = toISODate(mondayOf(rawValue))
  weekStart.value = iso
  loadWeek(iso)
}

function validate() {
  if (!form.title.trim()) return { field: 'title', message: 'Mission title is required.' }
  if (!form.riddleText.trim()) return { field: 'riddleText', message: 'Riddle text is required.' }
  if (!form.targetLocationId) {
    return { field: 'targetLocationId', message: 'Location A is required.' }
  }
  if (form.type === 'segment') {
    if (!form.targetLocationId2) {
      return { field: 'targetLocationId2', message: 'Location B is required for a segment.' }
    }
    if (String(form.targetLocationId2) === String(form.targetLocationId)) {
      return { field: 'targetLocationId2', message: 'Location B must differ from Location A.' }
    }
  }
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
    await api.adminSaveMission(
      {
        week_start: weekStart.value,
        type: form.type,
        title: form.title,
        riddle_text: form.riddleText,
        target_location_id: Number(form.targetLocationId),
        target_location_id_2: form.type === 'segment' ? Number(form.targetLocationId2) : null,
        direction: null,
      },
      auth.token,
    )
    notFound.value = false
    showToast(`Mission saved for week of ${weekStart.value}.`)
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="panel">
    <div v-if="loading" class="card skeleton" aria-hidden="true"></div>

    <template v-else>
      <label class="admin-field">
        <span class="admin-field-label">Week</span>
        <input
          type="date"
          :value="weekStart"
          class="admin-input"
          @change="onWeekInputChange($event.target.value)"
        />
      </label>

      <p v-if="notFound" class="hint">No mission yet for this week — fill in the form to create one.</p>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>

      <TextField v-model="form.title" label="Mission title" :error="fieldErrors.title" />

      <div class="type-toggle">
        <button
          type="button"
          :class="{ active: form.type === 'single' }"
          @click="form.type = 'single'"
        >
          Single location
        </button>
        <button
          type="button"
          :class="{ active: form.type === 'segment' }"
          @click="form.type = 'segment'"
        >
          Segment
        </button>
      </div>

      <label class="admin-field">
        <span class="admin-field-label">Location A</span>
        <select v-model="form.targetLocationId" class="admin-input">
          <option value="" disabled>Select a location</option>
          <option v-for="loc in activeLocations" :key="loc.id" :value="loc.id">{{ loc.name }}</option>
        </select>
        <span v-if="fieldErrors.targetLocationId" class="admin-field-error">
          {{ fieldErrors.targetLocationId }}
        </span>
      </label>

      <label v-if="form.type === 'segment'" class="admin-field">
        <span class="admin-field-label">Location B</span>
        <select v-model="form.targetLocationId2" class="admin-input">
          <option value="" disabled>Select a location</option>
          <option v-for="loc in activeLocations" :key="loc.id" :value="loc.id">{{ loc.name }}</option>
        </select>
        <span v-if="fieldErrors.targetLocationId2" class="admin-field-error">
          {{ fieldErrors.targetLocationId2 }}
        </span>
      </label>

      <label class="admin-field">
        <span class="admin-field-label">Riddle text</span>
        <textarea v-model="form.riddleText" rows="4" class="admin-input"></textarea>
        <span v-if="fieldErrors.riddleText" class="admin-field-error">{{ fieldErrors.riddleText }}</span>
      </label>

      <CtaButton :loading="saving" @click="onSave">Save mission</CtaButton>
      <RouterLink :to="{ name: 'home' }" class="preview-link">Preview as runner →</RouterLink>
    </template>

    <Toast :message="toastMessage" />
  </div>
</template>

<style scoped>
.panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.card {
  background: var(--bg-card);
  border-radius: var(--radius);
  padding: 16px;
}

.skeleton {
  height: 200px;
  background: var(--line);
  opacity: 0.5;
}

.hint {
  color: var(--ink-soft);
  font-size: 13px;
}

.form-error {
  font-size: 13px;
  color: var(--error);
}

.type-toggle {
  display: flex;
  background: var(--bg-card);
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  padding: 4px;
}

.type-toggle button {
  flex: 1;
  border: none;
  background: transparent;
  padding: 8px 12px;
  border-radius: var(--radius-pill);
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-soft);
}

.type-toggle button.active {
  background: var(--forest);
  color: #fff;
}

.preview-link {
  align-self: center;
  color: var(--forest);
  text-decoration: underline;
  font-size: 13px;
}
</style>
