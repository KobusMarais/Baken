// Shared between playwright.config.js and global-setup.js — the disposable e2e
// backend's port/DB/admin credentials, kept in one place so they can't drift apart.
export const BACKEND_PORT = 8001
export const FRONTEND_PORT = 5175

export const E2E_BACKEND_ENV = {
  DATABASE_URL: 'postgresql+asyncpg://baken:baken@localhost:5433/baken_e2e',
  JWT_SECRET: 'e2e-test-secret-not-for-prod',
  ADMIN_EMAIL: 'e2e-admin@example.com',
  ADMIN_PASSWORD: 'e2e-admin-pass-1234',
  CORS_ORIGINS: `http://localhost:${FRONTEND_PORT}`,
}
