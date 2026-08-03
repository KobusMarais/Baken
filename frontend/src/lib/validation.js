export const PASSWORD_MIN_LEN = 8

export function isNonEmpty(value) {
  return typeof value === 'string' && value.trim().length > 0
}

export function looksLikeEmail(value) {
  return typeof value === 'string' && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)
}

export function isPasswordLongEnough(password) {
  return typeof password === 'string' && password.length >= PASSWORD_MIN_LEN
}

export function passwordsMatch(password, confirmPassword) {
  return password === confirmPassword
}

/** Shared by Register and Reset-password (both collect password + confirm). */
export function validatePassword(password, confirmPassword) {
  if (!isNonEmpty(password)) {
    return { field: 'password', message: 'Password is required.' }
  }
  if (!isPasswordLongEnough(password)) {
    return { field: 'password', message: `Password must be at least ${PASSWORD_MIN_LEN} characters.` }
  }
  if (!passwordsMatch(password, confirmPassword)) {
    return { field: 'confirmPassword', message: 'Passwords do not match.' }
  }
  return null
}

export function validateLogin({ email, password }) {
  if (!isNonEmpty(email)) return { field: 'email', message: 'Email is required.' }
  if (!looksLikeEmail(email)) return { field: 'email', message: 'Enter a valid email address.' }
  if (!isNonEmpty(password)) return { field: 'password', message: 'Password is required.' }
  return null
}

export function validateRegister({ displayName, email, password, confirmPassword }) {
  if (!isNonEmpty(displayName)) {
    return { field: 'displayName', message: 'Display name is required.' }
  }
  if (!isNonEmpty(email)) return { field: 'email', message: 'Email is required.' }
  if (!looksLikeEmail(email)) return { field: 'email', message: 'Enter a valid email address.' }
  return validatePassword(password, confirmPassword)
}

export function validateForgotPassword({ email }) {
  if (!isNonEmpty(email)) return { field: 'email', message: 'Email is required.' }
  if (!looksLikeEmail(email)) return { field: 'email', message: 'Enter a valid email address.' }
  return null
}

export function validateResetPassword({ password, confirmPassword }) {
  return validatePassword(password, confirmPassword)
}
