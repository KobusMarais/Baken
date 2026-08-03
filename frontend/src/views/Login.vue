<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { validateLogin } from '../lib/validation'
import TextField from '../components/TextField.vue'
import CtaButton from '../components/CtaButton.vue'

const auth = useAuthStore()
const router = useRouter()

const form = reactive({ email: '', password: '' })
const fieldErrors = reactive({ email: '', password: '' })
const formError = ref('')
const submitting = ref(false)

function clearErrors() {
  fieldErrors.email = ''
  fieldErrors.password = ''
  formError.value = ''
}

async function onSubmit() {
  clearErrors()

  const invalid = validateLogin(form)
  if (invalid) {
    fieldErrors[invalid.field] = invalid.message
    return
  }

  submitting.value = true
  try {
    await auth.login(form)
    router.push({ name: 'home' })
  } catch (err) {
    formError.value =
      err.code === 'INVALID_CREDENTIALS' ? 'Email or password is incorrect.' : err.message
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="screen">
    <p class="eyebrow">Log in</p>
    <h1>Welcome back</h1>
    <form class="form" @submit.prevent="onSubmit">
      <TextField
        v-model="form.email"
        label="Email"
        type="email"
        autocomplete="email"
        :error="fieldErrors.email"
        :disabled="submitting"
      />
      <TextField
        v-model="form.password"
        label="Password"
        type="password"
        autocomplete="current-password"
        :error="fieldErrors.password"
        :disabled="submitting"
      />
      <p v-if="formError" class="form-error" role="alert">{{ formError }}</p>
      <CtaButton type="submit" :loading="submitting">Log in</CtaButton>
    </form>
    <RouterLink :to="{ name: 'forgot-password' }" class="link">Forgot password?</RouterLink>
    <RouterLink :to="{ name: 'register' }" class="link">Need an account? Create one</RouterLink>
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

.form-error {
  font-size: 13px;
  color: var(--error);
}

.link {
  color: var(--forest);
  text-decoration: underline;
}
</style>
