import { describe, expect, it } from 'vitest'
import {
  validateForgotPassword,
  validateLogin,
  validatePassword,
  validateRegister,
  validateResetPassword,
} from './validation'

describe('validatePassword (test-plan.md unit #9)', () => {
  it('matching passwords >= 8 chars is valid', () => {
    expect(validatePassword('correcthorse', 'correcthorse')).toBeNull()
  })

  it('mismatched passwords is invalid with the right field', () => {
    const result = validatePassword('correcthorse', 'somethingelse')
    expect(result).toEqual({ field: 'confirmPassword', message: 'Passwords do not match.' })
  })

  it('password under 8 chars is invalid', () => {
    const result = validatePassword('short1', 'short1')
    expect(result?.field).toBe('password')
  })

  it('blank password is invalid', () => {
    const result = validatePassword('', '')
    expect(result?.field).toBe('password')
  })
})

describe('validateLogin', () => {
  it('valid email + non-empty password passes', () => {
    expect(validateLogin({ email: 'a@example.com', password: 'x' })).toBeNull()
  })

  it('blank email is invalid', () => {
    expect(validateLogin({ email: '', password: 'x' })?.field).toBe('email')
  })

  it('blank password is invalid', () => {
    expect(validateLogin({ email: 'a@example.com', password: '' })?.field).toBe('password')
  })

  it('malformed email is invalid', () => {
    expect(validateLogin({ email: 'not-an-email', password: 'x' })?.field).toBe('email')
  })
})

describe('validateRegister', () => {
  const base = {
    displayName: 'Kobus',
    email: 'kobus@example.com',
    password: 'correcthorse',
    confirmPassword: 'correcthorse',
  }

  it('all fields valid passes', () => {
    expect(validateRegister(base)).toBeNull()
  })

  it('blank display name is invalid', () => {
    expect(validateRegister({ ...base, displayName: '' })?.field).toBe('displayName')
  })

  it('mismatched passwords is invalid', () => {
    expect(validateRegister({ ...base, confirmPassword: 'different' })?.field).toBe(
      'confirmPassword',
    )
  })

  it('password under 8 chars is invalid', () => {
    expect(validateRegister({ ...base, password: 'short1', confirmPassword: 'short1' })?.field).toBe(
      'password',
    )
  })
})

describe('validateForgotPassword', () => {
  it('valid email passes', () => {
    expect(validateForgotPassword({ email: 'a@example.com' })).toBeNull()
  })

  it('blank email is invalid', () => {
    expect(validateForgotPassword({ email: '' })?.field).toBe('email')
  })
})

describe('validateResetPassword', () => {
  it('matching passwords >= 8 chars is valid', () => {
    expect(validateResetPassword({ password: 'correcthorse', confirmPassword: 'correcthorse' })).toBeNull()
  })

  it('mismatched passwords is invalid', () => {
    expect(
      validateResetPassword({ password: 'correcthorse', confirmPassword: 'nope' })?.field,
    ).toBe('confirmPassword')
  })
})
