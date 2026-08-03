import { ref } from 'vue'
import { defineStore } from 'pinia'
import { getCachedLocations, setCachedLocations } from '../lib/idb'

export const useLocationsStore = defineStore('locations', () => {
  const items = ref([])
  // False until we've attempted at least one cache read/write, so the Tag screen's
  // no-cache guard doesn't flash true before hydration has had a chance to run.
  const ready = ref(false)

  async function setLocations(list) {
    items.value = list
    ready.value = true
    await setCachedLocations(list)
  }

  async function hydrateFromCache() {
    const cached = await getCachedLocations()
    if (cached) items.value = cached
    ready.value = true
  }

  return { items, ready, setLocations, hydrateFromCache }
})
