# Hosting & Deployment Guide — LODU

This guide covers two production-ready ways to host the **Ludo Game (`/play`)**, **Admin Panel (`/`)**, **FastAPI + WebSocket Backend**, and **PostgreSQL 16 Database**.

---

## Option 1: Free Managed Cloud (Recommended to Start)

Stack: **GitHub + Neon (PostgreSQL 16) + Render (FastAPI + WS) + Vercel (Game + Admin Panel)**

### 1. Push the Repository to GitHub
Create a new empty repository on GitHub, then run:
```powershell
cd "D:\vibe code work\LODU"
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin master
```

### 2. Create a Free PostgreSQL 16 Database (Neon or Supabase)
1. Sign up at [neon.tech](https://neon.tech) (or [supabase.com](https://supabase.com)) and create a project.
2. Copy the PostgreSQL connection string.
3. Replace the scheme `postgresql://` with **`postgresql+asyncpg://`**.
   - Example: `postgresql+asyncpg://user:password@ep-example.neon.tech/neondb?ssl=require`

### 3. Generate Strong JWT Secrets
Run this twice to generate two **different** secret keys:
```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 4. Deploy the Backend on Render (Free Web Service)
1. Go to [render.com](https://render.com) → **New → Web Service** → connect your GitHub repo.
2. Configure:
   - **Root Directory:** `backend`
   - **Runtime:** `Docker` (uses `backend/Dockerfile`)
   - **Health Check Path:** `/health`
   - **Instances:** `1` (keep at 1 replica until rate limiter & WS manager are moved to Redis pub/sub)
3. Add **Environment Variables**:

| Variable | Value |
| --- | --- |
| `APP_ENV` | `production` |
| `DATABASE_URL` | `postgresql+asyncpg://<your-neon-url>` |
| `JWT_PLAYER_SECRET_KEY` | `<generated-secret-1>` |
| `JWT_ADMIN_SECRET_KEY` | `<generated-secret-2>` |
| `CORS_ORIGINS` | `https://<your-vercel-domain>.vercel.app` |
| `SEED_ADMIN_USERNAME` | `superadmin` |
| `SEED_ADMIN_EMAIL` | `<your-admin-email>` |
| `SEED_ADMIN_PASSWORD` | `<strong-initial-password>` |

4. After the first deploy succeeds, open the service **Shell** (or run locally pointing `DATABASE_URL` at Neon) and run once:
```bash
alembic -c /database/alembic.ini upgrade head
python /database/seeds/seed.py
```
5. **Remove `SEED_ADMIN_PASSWORD`** from Render environment variables after seeding.

### 5. Deploy the Game + Admin Panel on Vercel (Free)
1. Go to [vercel.com](https://vercel.com) → **Add New → Project** → import the same GitHub repo.
2. Configure:
   - **Root Directory:** `admin_panel`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Add **Environment Variables**:

| Variable | Value |
| --- | --- |
| `VITE_API_BASE_URL` | `https://<your-render-service>.onrender.com/api/v1` |
| `VITE_WS_BASE_URL` | `wss://<your-render-service>.onrender.com` |

4. Click **Deploy**. Your live URLs will be:
   - **Ludo Game:** `https://<your-vercel-domain>.vercel.app/play`
   - **Admin Panel:** `https://<your-vercel-domain>.vercel.app/`

> `admin_panel/vercel.json` is already included so refreshing `/play` or `/dice-control` never returns a 404.

---

## Option 2: Single VPS with Docker Compose + Caddy (Best Performance)

Recommended if you want zero cold starts and full control (e.g. Oracle Always Free, Hetzner, DigitalOcean).

### 1. Prepare the Server
Install Docker & Docker Compose on Ubuntu, clone the repo, and copy `.env.example` to `.env` with strong unique secrets:
```bash
git clone https://github.com/<your-username>/<your-repo>.git LODU
cd LODU
cp .env.example .env
nano .env
```

### 2. Start Containers, Migrate & Seed
```bash
docker compose up -d --build
docker compose exec backend alembic -c /database/alembic.ini upgrade head
docker compose exec backend python /database/seeds/seed.py
```

### 3. Add Automatic Free HTTPS/WSS with Caddy
Install Caddy on the host and create `/etc/caddy/Caddyfile`:
```caddyfile
yourdomain.com {
    handle /api/* {
        reverse_proxy localhost:8000
    }
    handle /ws/* {
        reverse_proxy localhost:8000
    }
    handle /health {
        reverse_proxy localhost:8000
    }
    handle {
        reverse_proxy localhost:5173
    }
}
```
Then reload Caddy:
```bash
sudo systemctl reload caddy
```

---

## Production Security Checklist
- [ ] `APP_ENV=production` is set (disables permissive dev LAN CORS regex).
- [ ] `CORS_ORIGINS` lists only your exact `https://` frontend domain(s).
- [ ] `JWT_PLAYER_SECRET_KEY` and `JWT_ADMIN_SECRET_KEY` are unique, random, ≥ 32 chars.
- [ ] `SEED_ADMIN_PASSWORD` is removed after initial database seed.
- [ ] Both HTTP API and WebSockets run exclusively over **`https://`** and **`wss://`**.
- [ ] PostgreSQL backups are enabled on your host/provider.

---

## Common Troubleshooting

| Symptom | Fix |
| --- | --- |
| `Failed to fetch` on login | Verify `VITE_API_BASE_URL` uses `https://` and matches `CORS_ORIGINS` on backend exactly (no trailing slash). |
| Refreshing `/play` gives 404 | Confirm `admin_panel/vercel.json` is deployed (SPA rewrite to `/index.html`). |
| WebSocket won't connect | Use **`wss://`** (not `ws://`) when the site is served over `https://`. |
| First request is slow (~30s) | Free Render services sleep when idle; hit `/health` to wake it up, or upgrade to an always-on instance / VPS. |
