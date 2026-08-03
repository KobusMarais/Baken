<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useAuthStore } from '../../stores/auth'
import { api } from '../../lib/api'
import { useToast } from '../../lib/useToast'
import TextField from '../../components/TextField.vue'
import CtaButton from '../../components/CtaButton.vue'
import Toast from '../../components/Toast.vue'

const auth = useAuthStore()
const { message: toastMessage, show: showToast } = useToast()

const loading = ref(true)
const error = ref('')
const locations = ref([])
const togglingId = ref(null)

const form = reactive({ name: '', type: 'peak', latitude: '', longitude: '', elevation: '', range: '' })
const fieldErrors = reactive({ name: '', latitude: '', longitude: '' })
const creating = ref(false)

async function load() {
  loading.value = true
  error.value = ''
  try {
    locations.value = await api.adminLocations(auth.token)
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}
onMounted(load)

function validate() {
  if (!form.name.trim()) return { field: 'name', message: 'Name is required.' }
  const lat = Number(form.latitude)
  if (form.latitude === '' || Number.isNaN(lat) || lat < -90 || lat > 90) {
    return { field: 'latitude', message: 'Latitude must be between -90 and 90.' }
  }
  const lon = Number(form.longitude)
  if (form.longitude === '' || Number.isNaN(lon) || lon < -180 || lon > 180) {
    return { field: 'longitude', message: 'Longitude must be between -180 and 180.' }
  }
  return null
}

async function onCreate() {
  fieldErrors.name = ''
  fieldErrors.latitude = ''
  fieldErrors.longitude = ''
  error.value = ''

  const invalid = validate()
  if (invalid) {
    fieldErrors[invalid.field] = invalid.message
    return
  }

  creating.value = true
  try {
    const created = await api.adminCreateLocation(
      {
        name: form.name.trim(),
        type: form.type,
        latitude: Number(form.latitude),
        longitude: Number(form.longitude),
        elevation: form.elevation === '' ? null : Number(form.elevation),
        range: form.range.trim() === '' ? null : form.range.trim(),
      },
      auth.token,
    )
    locations.value = [...locations.value, created]
    form.name = ''
    form.type = 'peak'
    form.latitude = ''
    form.longitude = ''
    form.elevation = ''
    form.range = ''
    showToast(`${created.name} added.`)
  } catch (err) {
    error.value = err.message
  } finally {
    creating.value = false
  }
}

async function toggleActive(location) {
  togglingId.value = location.id
  try {
    const updated = await api.adminUpdateLocation(
      location.id,
      { is_active: !location.is_active },
      auth.token,
    )
    locations.value = locations.value.map((l) => (l.id === updated.id ? updated : l))
    showToast(`${updated.name} ${updated.is_active ? 'reactivated' : 'deactivated'}.`)
  } catch (err) {
    error.value = err.message
  } finally {
    togglingId.value = null
  }
}
</script>

<template>
  <div class="panel">
    <div v-if="loading" class="card skeleton" aria-hidden="true"></div>

    <template v-else>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>

      <ul class="list">
        <li v-for="loc in locations" :key="loc.id" class="list-item">
          <div class="list-main">
            <span class="list-name">{{ loc.name }}</span>
            <span class="list-meta">
              {{ loc.type }} · {{ loc.latitude.toFixed(4) }}, {{ loc.longitude.toFixed(4) }}
              <span v-if="!loc.is_active" class="inactive-badge">Inactive</span>
            </span>
          </div>
          <button
            type="button"
            class="toggle-btn"
            :disabled="togglingId === loc.id"
            @click="toggleActive(loc)"
          >
            {{ loc.is_active ? 'Deactivate' : 'Reactivate' }}
          </button>
        </li>
      </ul>

      <form class="add-form" @submit.prevent="onCreate">
        <p class="eyebrow">Add location</p>
        <TextField v-model="form.name" label="Name" :error="fieldErrors.name" />

        <label class="admin-field">
          <span class="admin-field-label">Type</span>
          <select v-model="form.type" class="admin-input">
            <option value="peak">Peak</option>
            <option value="trailhead">Trailhead</option>
            <option value="other">Other</option>
          </select>
        </label>

        <TextField v-model="form.latitude" label="Latitude" :error="fieldErrors.latitude" />
        <TextField v-model="form.longitude" label="Longitude" :error="fieldErrors.longitude" />
        <TextField v-model="form.elevation" label="Elevation (optional)" />
        <TextField v-model="form.range" label="Range (optional)" />

        <CtaButton type="submit" :loading="creating">Add location</CtaButton>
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

.list {
  list-style: none;
  padding: 0;
  margin: 0;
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

.list-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.list-name {
  font-weight: 500;
}

.list-meta {
  font-size: 12px;
  color: var(--ink-soft);
  font-family: var(--font-mono);
}

.inactive-badge {
  margin-left: 6px;
  color: var(--error);
  font-weight: 600;
}

.toggle-btn {
  border: 1px solid var(--line);
  background: transparent;
  border-radius: var(--radius-input);
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 600;
  color: var(--forest);
  white-space: nowrap;
}

.add-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
  border-top: 1px solid var(--line);
  padding-top: 16px;
}
</style>
