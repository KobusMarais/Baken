import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { api } from '../lib/api'
import { useLocationsStore } from './locations'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(null)
  const user = ref(null)

  const isAuthenticated = computed(() => token.value !== null)
  const isAdmin = computed(() => user.value?.is_admin === true)

  function setSession(newToken, newUser) {
    token.value = newToken
    user.value = newUser
  }

  function clearSession() {
    token.value = null
    user.value = null
  }

  // ui-ux.md §6.2/6.3: cache locations before landing on Home (FR-18). Best-effort —
  // a failed prefetch shouldn't block the user from reaching Home.
  async function afterAuthSuccess(accessToken) {
    token.value = accessToken
    user.value = await api.me(accessToken)
    try {
      await useLocationsStore().setLocations(await api.locations(accessToken))
    } catch {
      // Best-effort — a failed prefetch shouldn't block login/register. If a cache
      // already exists from a previous session it's left untouched; the Tag screen's
      // no-cache guard covers the case where there's truly nothing cached yet.
    }
  }

  async function register({ displayName, email, password }) {
    const data = await api.register({ display_name: displayName, email, password })
    await afterAuthSuccess(data.access_token)
  }

  async function login({ email, password }) {
    const data = await api.login({ email, password })
    await afterAuthSuccess(data.access_token)
  }

  return {
    token,
    user,
    isAuthenticated,
    isAdmin,
    setSession,
    clearSession,
    register,
    login,
  }
})
