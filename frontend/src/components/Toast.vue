<script setup>
defineProps({ message: { type: String, default: '' } })
</script>

<template>
  <div v-if="message" class="toast" role="status">{{ message }}</div>
</template>

<style scoped>
.toast {
  position: fixed;
  left: 20px;
  right: 20px;
  bottom: calc(20px + env(safe-area-inset-bottom));
  background: var(--forest-deep);
  color: #fff;
  padding: 12px 16px;
  border-radius: var(--radius);
  text-align: center;
  font-size: 13px;
  font-weight: 600;
  box-shadow: var(--shadow-raised);
  z-index: 50;
}
</style>
