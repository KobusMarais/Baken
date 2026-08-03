<script setup>
const tabs = [
  { name: 'home', label: 'Home' },
  { name: 'tag', label: 'Tag' },
  { name: 'leaderboard', label: 'Board' },
  { name: 'profile', label: 'Profile' },
]
</script>

<template>
  <nav class="bottom-nav">
    <RouterLink
      v-for="tab in tabs"
      :key="tab.name"
      :to="{ name: tab.name }"
      class="nav-item"
      :class="{ 'nav-item--tag': tab.name === 'tag' }"
      active-class="nav-item--active"
    >
      {{ tab.label }}
    </RouterLink>
  </nav>
</template>

<style scoped>
.bottom-nav {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  background: var(--bg-card);
  border-top: 1px solid var(--line);
  padding-bottom: env(safe-area-inset-bottom);
}

.nav-item {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 56px;
  font-family: var(--font-mono);
  font-size: 11px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  text-decoration: none;
  color: var(--ink-soft);
}

.nav-item--active {
  color: var(--forest);
  font-weight: 600;
}

.nav-item--tag {
  font-weight: 700;
}
</style>
