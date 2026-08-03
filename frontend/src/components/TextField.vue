<script setup>
defineProps({
  modelValue: { type: String, default: '' },
  label: { type: String, required: true },
  type: { type: String, default: 'text' },
  error: { type: String, default: '' },
  disabled: { type: Boolean, default: false },
  autocomplete: { type: String, default: 'off' },
})
defineEmits(['update:modelValue'])
</script>

<template>
  <label class="field">
    <span class="field-label">{{ label }}</span>
    <input
      :type="type"
      :value="modelValue"
      :disabled="disabled"
      :autocomplete="autocomplete"
      class="field-input"
      :class="{ 'field-input--error': error }"
      @input="$emit('update:modelValue', $event.target.value)"
    />
    <span v-if="error" class="field-error">{{ error }}</span>
  </label>
</template>

<style scoped>
.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}

.field-input {
  min-height: 44px;
  padding: 10px 12px;
  border-radius: var(--radius-input);
  border: 1px solid var(--line);
  background: var(--bg-card);
  color: var(--ink);
  font-family: var(--font-body);
  font-size: 15px;
}

.field-input:focus-visible {
  outline: 2px solid var(--forest);
  outline-offset: 1px;
}

.field-input--error {
  border-color: var(--error);
}

.field-error {
  font-size: 12px;
  color: var(--error);
}
</style>
