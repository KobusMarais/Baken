import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { deletePendingTag, getAllPendingTags, patchPendingTag, putPendingTag } from '../lib/idb'

export const usePendingTagsStore = defineStore('pendingTags', () => {
  const queue = ref([])

  const count = computed(() => queue.value.length)

  async function hydrate() {
    queue.value = await getAllPendingTags()
  }

  async function enqueue(tag) {
    await putPendingTag(tag)
    queue.value.push(tag)
  }

  async function remove(clientTagId) {
    await deletePendingTag(clientTagId)
    queue.value = queue.value.filter((t) => t.client_tag_id !== clientTagId)
  }

  // Bumps sync_attempts/last_attempt_at after a failed/rejected sync attempt —
  // the tag stays queued and retries on the next trigger.
  async function touch(clientTagId) {
    const current = queue.value.find((t) => t.client_tag_id === clientTagId)
    const updated = await patchPendingTag(clientTagId, {
      sync_attempts: (current?.sync_attempts ?? 0) + 1,
      last_attempt_at: new Date().toISOString(),
    })
    if (updated) {
      queue.value = queue.value.map((t) => (t.client_tag_id === clientTagId ? updated : t))
    }
  }

  return { queue, count, hydrate, enqueue, remove, touch }
})
