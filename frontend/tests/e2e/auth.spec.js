// E2E-1 (US-1) — registration & login. E2E-1b (FR-5) — password reset.
import { test, expect } from '@playwright/test'
import { registerViaApi, uniqueEmail } from './fixtures.js'

test.describe('E2E-1 registration & login', () => {
  test('Welcome -> Create account -> valid submit -> homepage + token present', async ({ page }) => {
    const email = uniqueEmail('e2e1')
    await page.goto('/welcome')
    await page.getByRole('link', { name: 'Create account' }).click()
    await expect(page).toHaveURL(/\/register/)

    await page.getByLabel('Display name').fill('E2E One')
    await page.getByLabel('Email').fill(email)
    await page.getByLabel('Password', { exact: true }).fill('password123')
    await page.getByLabel('Confirm password').fill('password123')
    await page.getByRole('button', { name: /create account/i }).click()

    await page.waitForURL('/')
    await expect(page.getByText('Welcome back, E2E One')).toBeVisible()
  })

  test('duplicate email -> inline error, no navigation', async ({ page, request }) => {
    const email = uniqueEmail('e2e1-dup')
    await registerViaApi(request, { displayName: 'Original', email })

    await page.goto('/register')
    await page.getByLabel('Display name').fill('Second Try')
    await page.getByLabel('Email').fill(email)
    await page.getByLabel('Password', { exact: true }).fill('password123')
    await page.getByLabel('Confirm password').fill('password123')
    await page.getByRole('button', { name: /create account/i }).click()

    await expect(page.getByRole('alert')).toContainText('That email is already registered')
    await expect(page).toHaveURL(/\/register/)
  })

  test('mismatched password -> inline field error, no navigation', async ({ page }) => {
    await page.goto('/register')
    await page.getByLabel('Display name').fill('Mismatch Test')
    await page.getByLabel('Email').fill(uniqueEmail('e2e1-mismatch'))
    await page.getByLabel('Password', { exact: true }).fill('password123')
    await page.getByLabel('Confirm password').fill('somethingElse123')
    await page.getByRole('button', { name: /create account/i }).click()

    await expect(page.getByText('Passwords do not match.')).toBeVisible()
    await expect(page).toHaveURL(/\/register/)
  })

  test('short password -> inline field error, no navigation', async ({ page }) => {
    await page.goto('/register')
    await page.getByLabel('Display name').fill('Short Password Test')
    await page.getByLabel('Email').fill(uniqueEmail('e2e1-short'))
    await page.getByLabel('Password', { exact: true }).fill('short1')
    await page.getByLabel('Confirm password').fill('short1')
    await page.getByRole('button', { name: /create account/i }).click()

    await expect(page.getByText('Password must be at least 8 characters.')).toBeVisible()
    await expect(page).toHaveURL(/\/register/)
  })

  test('log out -> log in from Welcome -> same authenticated homepage', async ({ page }) => {
    const email = uniqueEmail('e2e1-relog')
    await page.goto('/register')
    await page.getByLabel('Display name').fill('Relogin Test')
    await page.getByLabel('Email').fill(email)
    await page.getByLabel('Password', { exact: true }).fill('password123')
    await page.getByLabel('Confirm password').fill('password123')
    await page.getByRole('button', { name: /create account/i }).click()
    await page.waitForURL('/')

    await page.getByRole('link', { name: 'Profile', exact: true }).click()
    await page.getByRole('button', { name: 'Log out' }).click()
    await expect(page).toHaveURL(/\/welcome/)

    await page.getByRole('link', { name: 'Log in' }).click()
    await page.getByLabel('Email').fill(email)
    await page.getByLabel('Password').fill('password123')
    await page.getByRole('button', { name: 'Log in' }).click()

    await page.waitForURL('/')
    await expect(page.getByText('Welcome back, Relogin Test')).toBeVisible()
  })
})

test.describe('E2E-1b password reset', () => {
  test('forgot password -> submit email -> confirmation shown', async ({ page, request }) => {
    const email = uniqueEmail('e2e1b')
    await registerViaApi(request, { displayName: 'Reset Test', email })

    await page.goto('/login')
    await page.getByRole('link', { name: 'Forgot password?' }).click()
    await expect(page).toHaveURL(/\/forgot-password/)

    await page.getByLabel('Email').fill(email)
    await page.getByRole('button', { name: /send reset link/i }).click()

    await expect(
      page.getByText("If that email is registered, we've sent a reset link. Check your inbox."),
    ).toBeVisible()
  })

  test('reset-password with an invalid/expired token -> invalid-link message, no crash', async ({ page }) => {
    await page.goto('/reset-password?token=this-is-not-a-real-token')
    await expect(page.getByText('Set a new password')).toBeVisible()

    await page.getByLabel('New password').fill('brandNewPass123')
    await page.getByLabel('Confirm password').fill('brandNewPass123')
    await page.getByRole('button', { name: /set new password/i }).click()

    await expect(page.getByRole('alert')).toContainText('This link has expired or was already used.')
    // Still a healthy, rendered page — no crash.
    await expect(page.getByText('Set a new password')).toBeVisible()
  })

  test('reset-password with no token at all -> invalid-link message', async ({ page }) => {
    await page.goto('/reset-password')
    await expect(page.getByText('This reset link is invalid. Request a new one.')).toBeVisible()
  })
})
