<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { validateRegister } from '../lib/validation'
import TextField from '../components/TextField.vue'
import CtaButton from '../components/CtaButton.vue'

const auth = useAuthStore()
const router = useRouter()

const form = reactive({ displayName: '', email: '', password: '', confirmPassword: '' })
const fieldErrors = reactive({ displayName: '', email: '', password: '', confirmPassword: '' })
const formError = ref('')
const submitting = ref(false)

function clearErrors() {
  fieldErrors.displayName = ''
  fieldErrors.email = ''
  fieldErrors.password = ''
  fieldErrors.confirmPassword = ''
  formError.value = ''
}

async function onSubmit() {
  clearErrors()

  const invalid = validateRegister(form)
  if (invalid) {
    fieldErrors[invalid.field] = invalid.message
    return
  }

  submitting.value = true
  try {
    await auth.register(form)
    router.push({ name: 'home' })
  } catch (err) {
    formError.value =
      err.code === 'EMAIL_ALREADY_REGISTERED'
        ? 'That email is already registered. Log in instead?'
        : err.message
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="screen">
    <p class="eyebrow">Register</p>
    <h1>Create your account</h1>
    <form class="form" @submit.prevent="onSubmit">
      <TextField
        v-model="form.displayName"
        label="Display name"
        autocomplete="name"
        :error="fieldErrors.displayName"
        :disabled="submitting"
      />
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
      <p v-if="formError" class="form-error" role="alert">
        {{ formError }}
        <RouterLink v-if="formError.startsWith('That email')" :to="{ name: 'login' }" class="link">
          Log in
        </RouterLink>
      </p>
      <CtaButton type="submit" :loading="submitting">Create account</CtaButton>
    </form>
    <RouterLink :to="{ name: 'login' }" class="link">Already have an account? Log in</RouterLink>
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
