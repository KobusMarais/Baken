<script setup>
</script>

<template>
  <div class="screen screen--centered">
    <p class="eyebrow">Baken</p>
    <h1 class="wordmark">BAKEN</h1>
    <p class="tagline">
      Tag the mountains around George. Solve the weekly riddle. Run with your people.
    </p>
    <RouterLink :to="{ name: 'register' }" class="cta-btn cta-btn--primary">
      Create account
    </RouterLink>
    <RouterLink :to="{ name: 'login' }" class="cta-btn cta-btn--secondary">
      Log in
    </RouterLink>
  </div>
</template>

<style scoped>
.screen--centered {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 20px;
  text-align: center;
}

.wordmark {
  font-size: 28px;
  letter-spacing: 0.04em;
}

.tagline {
  color: var(--ink-soft);
  max-width: 320px;
  margin-bottom: 12px;
}

.cta-btn {
  width: 100%;
  max-width: 320px;
  min-height: 52px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: var(--radius);
  font-weight: 600;
  text-decoration: none;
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
</style>
