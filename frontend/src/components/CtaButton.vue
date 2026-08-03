<script setup>
defineProps({
  loading: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false },
  variant: { type: String, default: 'primary' }, // 'primary' | 'secondary'
  type: { type: String, default: 'button' },
})
</script>

<template>
  <button
    :type="type"
    class="cta-btn"
    :class="`cta-btn--${variant}`"
    :disabled="disabled || loading"
  >
    {{ loading ? 'Working…' : undefined }}
    <slot v-if="!loading" />
  </button>
</template>

<style scoped>
.cta-btn {
  width: 100%;
  min-height: 52px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: var(--radius);
  font-weight: 600;
  font-family: var(--font-body);
  font-size: 15px;
  border: none;
  cursor: pointer;
  transition: transform 150ms ease-out;
}

.cta-btn:active:not(:disabled) {
  transform: scale(0.98);
}

.cta-btn--primary {
  background: var(--forest);
  color: #fff;
}

.cta-btn--secondary {
  background: transparent;
  color: var(--forest);
  border: 1px solid var(--line);
}

.cta-btn:disabled {
  background: var(--line);
  color: var(--ink-soft);
  cursor: default;
}
</style>
