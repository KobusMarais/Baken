# Baken

Trail-running PWA for the George / Outeniqua area. See the spec set one level up
(`../constitution.md`, `../spec.md`, `../architecture.md`, `../data-model.md`,
`../api-contract.md`, `../scoring-engine.md`, `../ui-ux.md`, `../test-plan.md`,
`../build-plan.md`) for the authoritative design — this README only covers running
this repo locally.

## Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in real values
uvicorn app.main:app --reload
```

API docs at `http://localhost:8000/docs`. Health check at `/health`.

Run tests: `pytest` (from `backend/`).

## Frontend

```bash
cd frontend
npm install
cp .env.example .env   # fill in real values
npm run dev
```

Dev server at `http://localhost:5173`.

## Git hooks

This repo uses [pre-commit](https://pre-commit.com) to run backend unit tests before every
push. Install once:

```bash
pip install pre-commit   # or install into backend/.venv
pre-commit install --hook-type pre-push
```

## Database

Postgres 14+. Local dev runs it in Docker on port **5433** (5432 is reserved by another
project on this machine) — see `backend/.env.example` for the connection string.
