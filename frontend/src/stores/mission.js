import { ref } from 'vue'
import { defineStore } from 'pinia'

export const useMissionStore = defineStore('mission', () => {
  const current = ref(null)

  function setCurrentMission(mission) {
    current.value = mission
  }

  return { current, setCurrentMission }
})
