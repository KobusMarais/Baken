<script setup>
import { reactive, ref } from 'vue'
import { api } from '../lib/api'
import { validateForgotPassword } from '../lib/validation'
import TextField from '../components/TextField.vue'
import CtaButton from '../components/CtaButton.vue'

const form = reactive({ email: '' })
const fieldErrors = reactive({ email: '' })
const formError = ref('')
const submitting = ref(false)
const sent = ref(false)

async function onSubmit() {
  fieldErrors.email = ''
  formError.value = ''

  const invalid = validateForgotPassword(form)
  if (invalid) {
    fieldErrors[invalid.field] = invalid.message
    return
  }

  submitting.value = true
  try {
    await api.forgotPassword(form)
    sent.value = true
  } catch (err) {
    formError.value = err.message
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="screen">
    <p class="eyebrow">Forgot password</p>
    <h1>Reset your password</h1>

    <p v-if="sent" class="hint">
      If that email is registered, we've sent a reset link. Check your inbox.
    </p>
    <form v-else class="form" @submit.prevent="onSubmit">
      <TextField
        v-model="form.email"
        label="Email"
        type="email"
        autocomplete="email"
        :error="fieldErrors.email"
        :disabled="submitting"
      />
      <p v-if="formError" class="form-error" role="alert">{{ formError }}</p>
      <CtaButton type="submit" :loading="submitting">Send reset link</CtaButton>
    </form>

    <RouterLink :to="{ name: 'login' }" class="link">Back to login</RouterLink>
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
</style>
