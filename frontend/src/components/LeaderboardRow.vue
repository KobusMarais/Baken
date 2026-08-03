<script setup>
import { initials } from '../lib/format'

defineProps({
  row: { type: Object, required: true },
  isMe: { type: Boolean, default: false },
})
</script>

<template>
  <div class="lb-row" :class="{ 'lb-row--me': isMe }">
    <template v-if="isMe && row.points === 0">
      <span class="rank">—</span>
      <span class="avatar">{{ initials(row.display_name) }}</span>
      <span class="name">Tag a location to get on the board.</span>
    </template>
    <template v-else>
      <span class="rank" :class="`rank--${row.rank}`">{{ row.rank }}</span>
      <span class="avatar">{{ initials(row.display_name) }}</span>
      <span class="name">
        {{ row.display_name }}<span v-if="isMe" class="you-tag">You</span>
      </span>
      <span class="points">{{ row.points }}</span>
    </template>
  </div>
</template>

<style scoped>
.lb-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: var(--radius);
  background: var(--bg-card);
  box-shadow: var(--shadow-soft);
}

.lb-row--me {
  border-left: 3px solid var(--forest);
}

.rank {
  font-family: var(--font-mono);
  font-weight: 600;
  width: 24px;
  text-align: center;
  color: var(--ink-soft);
}

.rank--1 {
  color: var(--gold);
}

.rank--2,
.rank--3 {
  color: var(--stone);
}

.avatar {
  width: 32px;
  height: 32px;
  border-radius: var(--radius-pill);
  background: var(--stone-pale);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 600;
  color: var(--forest-deep);
  flex-shrink: 0;
}

.name {
  flex: 1;
  font-weight: 500;
}

.you-tag {
  margin-left: 8px;
  font-size: 10px;
  font-family: var(--font-mono);
  color: var(--forest);
  border: 1px solid var(--forest);
  border-radius: var(--radius-pill);
  padding: 1px 6px;
}

.points {
  font-family: var(--font-mono);
  font-weight: 600;
}
</style>
