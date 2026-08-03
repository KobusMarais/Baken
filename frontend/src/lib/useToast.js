import { ref } from 'vue'

// ui-ux.md §4 — transient bottom toast, auto-dismiss 3s.
export function useToast() {
  const message = ref('')
  let timeoutId = null

  function show(text) {
    message.value = text
    clearTimeout(timeoutId)
    timeoutId = setTimeout(() => {
      message.value = ''
    }, 3000)
  }

  return { message, show }
}
