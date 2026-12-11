# Phone testing runbook (Cloudflare Tunnel)

Purpose: run the full Baken stack locally and expose it to the internet via two
ephemeral Cloudflare Tunnels, so it can be opened on a phone (same wifi or not —
tunnels work over any connection) for real-device GPS testing or demos.

Say to Claude Code: **"Follow phone-testing-runbook.md to start the app up for
phone access"** (or "...to shut it down").

## Prerequisites (one-time, already done)
- `~/bin/cloudflared` installed and executable (v2026.7.3 at time of writing).
- Docker containers `baken-postgres` and `baken-pgadmin` already created (just
  need starting, not re-creating).
- `backend/.venv` already set up with dependencies installed.
- `frontend/vite.config.js` already has `server.allowedHosts: ['.trycloudflare.com']`
  — this is permanent and does not need to change per session.

## Startup sequence

1. **Start Docker containers** (preserves existing data — peaks, users, etc.):
   ```
   docker start baken-postgres baken-pgadmin
   ```

2. **Start the backend** (must activate the venv first — `uvicorn` is not on
   the global PATH):
   ```
   cd backend
   source .venv/bin/activate
   nohup uvicorn app.main:app --host 0.0.0.0 --port 8000 > /tmp/backend.log 2>&1 &
   disown
   ```
   Verify: `curl -s -o /dev/null -w '%{http_code}' http://localhost:8000/docs` → `200`

3. **Start the frontend**:
   ```
   cd frontend
   nohup npm run dev -- --host 0.0.0.0 --port 5173 > /tmp/frontend.log 2>&1 &
   disown
   ```
   Verify: `curl -s -o /dev/null -w '%{http_code}' http://localhost:5173/` → `200`

   `--host 0.0.0.0` is required on both so the tunnels (which connect from
   outside the machine) can reach them — Vite/uvicorn default to `localhost` only.

4. **Open two Cloudflare quick tunnels**:
   ```
   nohup ~/bin/cloudflared tunnel --url http://localhost:8000 > /tmp/tunnel-backend.log 2>&1 &
   disown
   nohup ~/bin/cloudflared tunnel --url http://localhost:5173 > /tmp/tunnel-frontend.log 2>&1 &
   disown
   sleep 8
   grep -o 'https://[a-zA-Z0-9-]*\.trycloudflare\.com' /tmp/tunnel-backend.log | head -1
   grep -o 'https://[a-zA-Z0-9-]*\.trycloudflare\.com' /tmp/tunnel-frontend.log | head -1
   ```
   Each run produces a **brand-new random URL** — this is expected and unavoidable
   with quick tunnels (no account, no fixed hostname).

5. **Wire the new URLs into config**:
   - `frontend/.env.local` — set (create if missing):
     ```
     VITE_API_BASE_URL=<backend tunnel URL from step 4>
     ```
   - `backend/.env` — update `CORS_ORIGINS` to:
     ```
     CORS_ORIGINS=http://localhost:5173,<frontend tunnel URL from step 4>
     ```

6. **Restart backend and frontend** so they pick up the new env values
   (`VITE_API_BASE_URL` and `CORS_ORIGINS` are both read only at process start):
   ```
   kill <old uvicorn pid> <old vite pid>
   ```
   then re-run the exact start commands from steps 2 and 3. The tunnels
   themselves do **not** need restarting — they keep pointing at the same local
   port regardless of what's listening behind it.

7. **Verify end-to-end** (use `-4`; this sandbox has no IPv6 egress and will
   give false failures otherwise — not an issue on a real phone):
   ```
   curl -4 -s -o /dev/null -w '%{http_code}' <frontend tunnel URL>       # expect 200
   curl -4 -s -o /dev/null -w '%{http_code}' <backend tunnel URL>/docs   # expect 200
   curl -4 -s -I -H "Origin: <frontend tunnel URL>" <backend tunnel URL>/api/peaks \
     | grep -i access-control-allow-origin                              # should echo frontend URL
   ```

8. **Hand off**: give the user the **frontend tunnel URL** to open on their
   phone. Login: `k.marais42@gmail.com` / `baken-temp-2026` (password was reset
   locally — see project memory/history; email delivery is not configured, so
   this is the only way in on this account).

## Shutdown sequence

```
# find and kill all four app processes
ps aux | grep -E "uvicorn|vite --host|cloudflared" | grep -v grep
kill <each pid found>

# stop (not remove) containers — preserves all data
docker stop baken-postgres baken-pgadmin
```

## Notes / gotchas
- Cloudflare quick tunnels are ephemeral and carry **no uptime guarantee** —
  fine for a live walk-over demo, not for leaving running unattended.
- Every restart of a tunnel = a new URL = steps 5–6 must be redone.
- `docker stop` (used here) preserves container data; `docker rm` would destroy
  it — never use `rm` on these containers without explicit confirmation.
- pgAdmin (`baken-pgadmin`, port 5050) is for DB inspection only — not required
  for phone access to work, but harmless to leave running alongside.
