# Deploying EatGood on Vercel + Neon PostgreSQL

This guide walks you through deploying **EatGood** as **two separate Vercel projects from one GitHub repository**:
- **Backend project** (`/backend`) — FastAPI running as a Vercel Python serverless function, connected to **Neon PostgreSQL**.
- **Frontend project** (`/frontend`) — React (Vite) static site with SPA rewrites.

No local filesystem writes or SQLite files are used in production. PDF escalation reports are generated in memory (`BytesIO`), and photo upload is disabled.

---

## 1. Repository Folder Structure

```text
EatGood/
├── DEPLOY.md                 # This deployment guide
├── README.md                 # Project overview, Mermaid diagram, demo script
├── backend/                  # Vercel Project 1 (Root Directory: backend)
│   ├── main.py               # Vercel FastAPI entrypoint (exposes `app`)
│   ├── requirements.txt      # Pinned Python dependencies + psycopg[binary]
│   ├── .env.example          # Env var template for local development
│   └── app/
│       ├── config.py         # Reads DATABASE_URL, JWT_SECRET, FRONTEND_URL, DEMO_MODE
│       ├── database.py       # SQLAlchemy engine & idempotent init_db()
│       ├── models.py         # ORM tables
│       ├── seed.py           # Seed script (`python -m app.seed`)
│       ├── pdf_report.py     # In-memory ReportLab PDF generator
│       ├── rate_limit.py     # In-memory login rate limiter (per-instance on serverless)
│       └── routers/          # API route modules
└── frontend/                 # Vercel Project 2 (Root Directory: frontend)
    ├── vercel.json           # SPA rewrite rule for deep links
    ├── package.json          # Vite + React + Tailwind + Recharts
    ├── .env.example          # Local VITE_API_URL template
    └── src/
        └── api/client.js     # Reads API base URL from import.meta.env.VITE_API_URL
```

---

## 2. Environment Variables Reference

### Backend Vercel Project (Root Directory: `backend`)

| Name | Example Value | Required? | Where to Set It |
| --- | --- | --- | --- |
| `DATABASE_URL` | `postgresql://neondb_owner:PASSWORD@ep-xyz-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require` | **Yes** (falls back to SQLite only if unset locally) | Vercel Dashboard → **Backend Project** → Settings → Environment Variables |
| `JWT_SECRET` | Generate with `python3 -c "import secrets; print(secrets.token_urlsafe(48))"` | **Yes** | Vercel Dashboard → **Backend Project** → Settings → Environment Variables |
| `FRONTEND_URL` | `https://frontend-eight-khaki-27.vercel.app` *(exact origin, NO trailing slash; additional trusted origin for custom deployments)* | **Yes** | Vercel Dashboard → **Backend Project** → Settings → Environment Variables |
| `DEMO_MODE` | `true` *(for demo)* or `false` *(afterwards, to hide demo credentials & disable reset)* | Yes | Vercel Dashboard → **Backend Project** → Settings → Environment Variables |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `180` *(recommended for demo day)* | Optional | Same (defaults to `30`) |
| `ESCALATION_DAYS` | `3` | Optional | Same (defaults to `3`) |
| `ESCALATION_GRACE_HOURS` | `24` | Optional | Same (defaults to `24`) |
| `ESCALATION_CLUSTER_COUNT` | `3` | Optional | Same (defaults to `3`) |
| `ESCALATION_CLUSTER_DAYS` | `7` | Optional | Same (defaults to `7`) |

> Notes:
> - Use Neon's **pooled** connection string (the host contains `-pooler`) for `DATABASE_URL`.
> - The code reads **only** `DATABASE_URL`. If Neon's Vercel integration creates differently named variables (e.g., `POSTGRES_URL`), add `DATABASE_URL` manually in Vercel Environment Variables.
> - If Neon gives you a URL starting with `postgres://`, EatGood automatically converts it to `postgresql://` for SQLAlchemy.
> - CORS explicitly allows `https://frontend-eight-khaki-27.vercel.app` and `http://localhost:5173`, plus the exact origin configured in `FRONTEND_URL`.
> - Recommended settings: set `ACCESS_TOKEN_EXPIRE_MINUTES=180` for demo day so sessions don't expire mid-demo, and switch `DEMO_MODE=false` afterwards (then redeploy).

### Frontend Vercel Project (Root Directory: `frontend`)

| Name | Example Value | Required? | Where to Set It |
| --- | --- | --- | --- |
| `VITE_API_URL` | `https://eatgood-backend.vercel.app` *(NO trailing slash)* | **Yes** | Vercel Dashboard → **Frontend Project** → Settings → Environment Variables |

> Remember: Vite embeds `VITE_*` variables **at build time**. Anytime you change `VITE_API_URL`, trigger a **Redeploy** of the frontend project.

---

## 3. Step-by-Step Vercel Dashboard Deployment

### Step A — Create a Neon PostgreSQL Database
1. Sign up / log in at [https://neon.tech](https://neon.tech) and create a new project (e.g., `eatgood-db`).
2. Pick a region close to you (e.g., Singapore / AWS Asia Pacific).
3. Copy the **pooled Connection String** (host contains `-pooler`, e.g., `postgresql://user:password@ep-...-pooler...neon.tech/neondb?sslmode=require`).

### Step B — Push Code to GitHub
Make sure your latest `EatGood` repo is pushed to GitHub (confirm `.env` files and `*.db` files are **not** committed — they are listed in `.gitignore`).

### Step C — Deploy the Backend Project (`backend`)
1. Go to [https://vercel.com/new](https://vercel.com/new) and import your GitHub repository.
2. Give it a clear name, e.g., `eatgood-backend`.
3. Click **Edit** next to **Root Directory** and select **`backend`**.
4. Framework Preset: leave as **FastAPI** (or **Other** — Vercel automatically detects `backend/main.py` exporting `app`).
5. Under **Environment Variables**, add:
   - `DATABASE_URL` = your Neon **pooled** connection string (host contains `-pooler`; note that the code reads only `DATABASE_URL`, so add it manually if Neon's Vercel integration creates differently named variables)
   - `JWT_SECRET` = a long random string
   - `FRONTEND_URL` = `https://placeholder.vercel.app` *(we will update this right after deploying the frontend)*
   - `DEMO_MODE` = `true` *(set to `false` after demo day)*
   - `ACCESS_TOKEN_EXPIRE_MINUTES` = `180` *(recommended for demo day)*
6. Click **Deploy**.
7. Once deployed, copy your backend URL (e.g., `https://eatgood-backend.vercel.app`).
8. Verify it works by opening `https://eatgood-backend.vercel.app/health` in your browser — you should see:
   ```json
   { "status": "ok", "app": "EatGood", "demo_mode": true, "photo_upload_enabled": false }
   ```

### Step D — Deploy the Frontend Project (`frontend`)
1. Go to [https://vercel.com/new](https://vercel.com/new) and import the **same** GitHub repository again.
2. Name it e.g., `eatgood-frontend`.
3. Click **Edit** next to **Root Directory** and select **`frontend`**.
4. Framework Preset: **Vite** (auto-detected).
   - Build Command: `npm run build`
   - Output Directory: `dist`
5. Under **Environment Variables**, add:
   - `VITE_API_URL` = `https://eatgood-backend.vercel.app` *(your real backend URL from Step C, NO trailing slash)*
6. Click **Deploy**.
7. Copy your live frontend URL (e.g., `https://eatgood-frontend.vercel.app`).

### Step E — Connect CORS (`FRONTEND_URL`)
1. Open the **Backend** Vercel project → **Settings** → **Environment Variables**.
2. Set `FRONTEND_URL` to your exact frontend URL (**no trailing slash**). The current production origin is `https://frontend-eight-khaki-27.vercel.app`; the backend also allows that origin explicitly.
3. Go to **Deployments** → click `...` on the latest deployment → **Redeploy** so the new `FRONTEND_URL` takes effect.

### How to Seed the Neon Database

You have two easy options:

#### Option 1 — From your laptop (recommended)
```bash
cd backend
source .venv/bin/activate
export DATABASE_URL="postgresql://USER:PASSWORD@HOST/neondb?sslmode=require"
export JWT_SECRET="any-random-string-for-config"
export FRONTEND_URL="https://eatgood-frontend.vercel.app"
python -m app.seed
```
This creates all tables (if missing) and seeds **Sri Sai Comforts PG** (`EG-DEMO26`), 1 owner, 20 residents, 3 pending requests, 7×4 menu, 14 days of ratings, 15 complaints, and 10 SUS responses.

#### Option 2 — Click "Reset demo data" in the UI
If `DEMO_MODE=true`, open your deployed frontend login page and click **Reset demo data**. That calls `POST /api/demo/reset` against the connected Neon database.

### Step F — Test Live
- Open `https://eatgood-frontend.vercel.app` → you should see the EatGood login page with the **Demo Mode Accounts** card (when `DEMO_MODE=true`).
- Refresh directly on `/login` or `/signup/resident` to verify `frontend/vercel.json` SPA rewrites work without 404s.

---

## 4. Troubleshooting

### CORS Errors (browser console: *"blocked by CORS policy"*)
- Production `https://frontend-eight-khaki-27.vercel.app` and local `http://localhost:5173` are explicitly allowed. For a custom frontend domain, set `FRONTEND_URL` to its exact origin (including `https://`, with no trailing slash) and redeploy the backend.
- Preview deployments get unique `*.vercel.app` URLs; add the desired preview origin as `FRONTEND_URL` and redeploy the backend.
- To verify the deployed API and preflight response:
  ```bash
  curl -i https://backend-one-ochre-11.vercel.app/health
  curl -i https://backend-one-ochre-11.vercel.app/api/demo/status \
    -H 'Origin: https://frontend-eight-khaki-27.vercel.app'
  curl -i -X OPTIONS 'https://backend-one-ochre-11.vercel.app/api/demo/status' \
    -H 'Origin: https://frontend-eight-khaki-27.vercel.app' \
    -H 'Access-Control-Request-Method: GET' \
    -H 'Access-Control-Request-Headers: authorization,content-type'
  ```

### 404 on API Routes or Deep Links
- **Frontend deep link 404** (e.g., refreshing `/owner` or `/status`): verify `frontend/vercel.json` exists inside the `frontend` Root Directory with the rewrite rule to `/index.html`.
- **Backend API 404** (e.g., calling `https://eatgood-backend.vercel.app/api/auth/login`):
  - Confirm **Root Directory** on the backend project is set to `backend` (not repo root).
  - Confirm `VITE_API_URL` in the frontend project has **no trailing slash** and points to the backend URL (not the frontend URL).
  - Confirm you **redeployed** the frontend after changing `VITE_API_URL` (Vite bakes it in at build time).
  - Check `https://eatgood-backend.vercel.app/health` directly first.

### Database Connection Errors
- **`JWT_SECRET is missing` / `FRONTEND_URL is missing` on startup (500 error):** double-check all required env vars are set in the **Production** environment (not just Preview) on the backend project, then Redeploy.
- **SSL or auth error connecting to Neon:** ensure your `DATABASE_URL` includes `?sslmode=require` at the end and the password has no unencoded special characters.
- **`ModuleNotFoundError: No module named 'psycopg'`:** verify `psycopg[binary]==3.3.11` is in `backend/requirements.txt` (SQLAlchemy 2.1 defaults `postgresql://` URLs to psycopg v3).
- **`postgres://` dialect error:** handled automatically in `backend/app/config.py` (`postgres://` → `postgresql://`).
- **Tables missing after cold start:** `init_db()` runs automatically on startup in `backend/app/main.py` using `Base.metadata.create_all(bind=engine)`, which is safe to run repeatedly. You can also run `python -m app.seed` once against Neon.
