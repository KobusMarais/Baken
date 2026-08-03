import { execFileSync, execSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { E2E_BACKEND_ENV } from './env.js'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const BACKEND_DIR = path.resolve(__dirname, '../../../backend')

// test-plan.md §2 — a disposable test Postgres seeded with exactly FX-1/FX-2/FX-3.
export default async function globalSetup() {
  console.log('[e2e global-setup] ensuring baken-postgres is running…')
  try {
    execSync('docker start baken-postgres', { stdio: 'inherit' })
  } catch {
    execSync(
      'docker run -d --name baken-postgres -p 5433:5432 -e POSTGRES_USER=baken -e POSTGRES_PASSWORD=baken -e POSTGRES_DB=baken postgres:14',
      { stdio: 'inherit' },
    )
  }
  await new Promise((resolve) => setTimeout(resolve, 1500)) // let Postgres finish accepting connections

  console.log('[e2e global-setup] ensuring baken_e2e database exists…')
  try {
    execFileSync('docker', ['exec', 'baken-postgres', 'psql', '-U', 'baken', '-d', 'postgres', '-c', 'CREATE DATABASE baken_e2e;'], {
      stdio: 'pipe',
    })
  } catch (err) {
    if (!String(err.stderr).includes('already exists')) throw err
  }

  const env = { ...process.env, ...E2E_BACKEND_ENV }

  console.log('[e2e global-setup] running migrations against baken_e2e…')
  execFileSync('.venv/bin/python', ['-m', 'alembic', 'upgrade', 'head'], {
    cwd: BACKEND_DIR,
    env,
    stdio: 'inherit',
  })

  console.log('[e2e global-setup] resetting + seeding FX-1/FX-2/FX-3 fixtures…')
  execFileSync('.venv/bin/python', ['seed_e2e.py'], {
    cwd: BACKEND_DIR,
    env,
    stdio: 'inherit',
  })
}
