<script setup>
import { reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../lib/api'
import { validateResetPassword } from '../lib/validation'
import TextField from '../components/TextField.vue'
import CtaButton from '../components/CtaButton.vue'

const route = useRoute()

const form = reactive({ password: '', confirmPassword: '' })
const fieldErrors = reactive({ password: '', confirmPassword: '' })
const formError = ref('')
const submitting = ref(false)
const done = ref(false)

async function onSubmit() {
  fieldErrors.password = ''
  fieldErrors.confirmPassword = ''
  formError.value = ''

  const invalid = validateResetPassword(form)
  if (invalid) {
    fieldErrors[invalid.field] = invalid.message
    return
  }

  submitting.value = true
  try {
    await api.resetPassword({ token: route.query.token, password: form.password })
    done.value = true
  } catch (err) {
    formError.value =
      err.code === 'INVALID_OR_EXPIRED_TOKEN'
        ? 'This link has expired or was already used. Request a new one.'
        : err.message
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="screen">
    <p class="eyebrow">Reset password</p>
    <h1>Set a new password</h1>

    <p v-if="!route.query.token" class="hint">This reset link is invalid. Request a new one.</p>

    <template v-else-if="done">
      <p class="hint">Your password has been updated.</p>
      <RouterLink :to="{ name: 'login' }" class="cta-btn cta-btn--primary">Log in</RouterLink>
    </template>

    <form v-else class="form" @submit.prevent="onSubmit">
      <TextField
        v-model="form.password"
        label="New password"
        type="password"
        autocomplete="new-password"
        :error="fieldErrors.password"
        :disabled="submitting"
      />
      <TextField
        v-model="form.confirmPassword"
        label="Confirm password"
        type="password"
        autocomplete="new-password"
        :error="fieldErrors.confirmPassword"
        :disabled="submitting"
      />
      <p v-if="formError" class="form-error" role="alert">{{ formError }}</p>
      <CtaButton type="submit" :loading="submitting">Set new password</CtaButton>
    </form>

    <RouterLink v-if="!done" :to="{ name: 'forgot-password' }" class="link">
      Request a new link
    </RouterLink>
  </div>
</template>

<style scoped>
.screen {
  flex: 1;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.hint {
  color: var(--ink-soft);
}

.form-error {
  font-size: 13px;
  color: var(--error);
}

.link {
  color: var(--forest);
  text-decoration: underline;
}

.cta-btn {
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
</style>
