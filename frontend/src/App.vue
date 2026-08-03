<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import BottomNav from './components/BottomNav.vue'

const route = useRoute()
const showNav = computed(() => route.meta.showNav === true)
</script>

<template>
  <main class="page" :class="{ 'page--with-nav': showNav }">
    <RouterView />
  </main>
  <BottomNav v-if="showNav" />
</template>

<style scoped>
.page {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.page--with-nav {
  padding-bottom: calc(56px + env(safe-area-inset-bottom));
}
</style>
