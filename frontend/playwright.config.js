import { defineConfig } from '@playwright/test'
import { BACKEND_PORT, FRONTEND_PORT, E2E_BACKEND_ENV } from './tests/e2e/env.js'

// build-plan.md Phase 13 / test-plan.md §2 — Playwright against the real Vue PWA +
// FastAPI backend, backed by a disposable test Postgres seeded with FX-1/FX-2/FX-3.
// Serial (workers: 1) on purpose: several specs mutate shared week-scoped state
// (missions, scoring-config versions) and must not interleave with each other.
export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: false,
  workers: 1,
  // A known headless-Chromium quirk (discovered during Phase 10 manual verification)
  // occasionally stalls a getCurrentPosition() call until its own internal timeout —
  // an environment flake, not app behavior (the app recovers correctly either way).
  // One retry absorbs that without masking a genuine, consistently-failing bug.
  retries: 1,
  reporter: [['list']],
  globalSetup: './tests/e2e/global-setup.js',
  use: {
    baseURL: `http://localhost:${FRONTEND_PORT}`,
    trace: 'retain-on-failure',
  },
  webServer: [
    {
      command: `.venv/bin/python -m uvicorn app.main:app --port ${BACKEND_PORT}`,
      cwd: '../backend',
      port: BACKEND_PORT,
      env: E2E_BACKEND_ENV,
      reuseExistingServer: false,
      timeout: 30_000,
    },
    {
      command: `npm run dev -- --mode e2e --port ${FRONTEND_PORT} --strictPort`,
      port: FRONTEND_PORT,
      reuseExistingServer: false,
      timeout: 30_000,
    },
  ],
})
