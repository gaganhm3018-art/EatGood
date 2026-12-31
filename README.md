# EatGood — PG & Hostel Mess Feedback & Food Safety Escalation

**EatGood** is a demo-ready, mobile-friendly full-stack web application built for a **VTU college community project**. Residents view the weekly menu, rate daily meals, raise complaints, and complete a built-in SUS usability survey. Mess owners approve residents, manage the weekly menu, track ratings/trends/impact metrics, and resolve complaints. Unresolved or serious hygiene complaints can be escalated to the food safety authority (**FSSAI Food Safety Connect**) with a pre-filled report (copyable text + downloadable PDF).

> **All 5 phases are complete!** Every file is written to be clean, readable, and easy to explain to project mentors.

---

## Architecture Diagram

```mermaid
flowchart LR
    subgraph Client["Frontend (React + Vite + Tailwind + Recharts)"]
        Login["Login / Signup + Demo Reset"]
        Status["Status Screen (Pending / Rejected / Removed)"]
        ResUI["Resident App (Menu, Ratings, Complaints, Escalation, SUS)"]
        OwnUI["Owner App (Dashboard, Impact, Residents, Menu, Complaints)"]
    end

    subgraph API["Backend (FastAPI + SQLAlchemy 2.0)"]
        Auth["Auth + JWT + bcrypt + Rate Limiter"]
        RBAC["RBAC & PG Tenant Isolation"]
        Core["Menu, Ratings, Complaints, Analytics, SUS"]
        Esc["Escalation Engine + ReportLab PDF"]
        Seed["Demo Seed & Reset (DEMO_MODE)"]
    end

    DB[("SQLite (local) / PostgreSQL (DATABASE_URL)")]
    FSSAI["FSSAI Food Safety Connect (Manual Filing + Ticket #)"]

    Login --> Auth
    Status --> Auth
    ResUI --> RBAC
    OwnUI --> RBAC
    RBAC --> Core
    RBAC --> Esc
    Login --> Seed
    Core --> DB
    Esc --> DB
    Seed --> DB
    Esc -. "User downloads PDF / copies text" .-> FSSAI
```

---

## Tech Stack

- **Frontend:** React 18 (Vite) + Tailwind CSS + Recharts + Lucide Icons
- **Backend:** FastAPI (Python 3.12) + SQLAlchemy 2.0 + ReportLab (PDF export)
- **Database:** SQLite locally, PostgreSQL-ready via `DATABASE_URL` in `.env`
- **Security:** Short-lived JWT (`PyJWT`, HS256), `bcrypt` password hashing, sliding-window login rate limiting (HTTP 429), Pydantic v2 input validation, strict RBAC & PG tenant isolation, secrets in `.env` only

---

## Demo Credentials (when `DEMO_MODE=true`)

Run `python -m app.seed` (already run once for `backend/eatgood.db`) or click **Reset demo data** on the login page.

| Role | Email | Password | Notes |
| --- | --- | --- | --- |
| **Owner** | `owner@eatgood.demo` | `Owner@123` | Sri Sai Comforts PG (Code: `EG-DEMO26`) |
| **Resident** | `ananya@eatgood.demo` | `Resident@123` | Has an unlocked serious hygiene complaint ready to escalate! |

Demo data includes: 20 approved residents (Indian names), 3 pending sign-up requests, full 7×4 menu, 14 days of meal ratings, 15 complaints across all statuses, and 10 SUS survey responses.

---

## Module Guide (for Mentor Walkthrough)

### Backend (`backend/app/`)
| Module | Purpose |
| --- | --- |
| `config.py` | Loads all secrets and configurable thresholds (`JWT_SECRET`, `DATABASE_URL`, `FRONTEND_URL`, `DEMO_MODE`, `ESCALATION_DAYS`, `ESCALATION_GRACE_HOURS`, rate limit settings) from env / `backend/.env`. Auto-converts `postgres://` → `postgresql://` for SQLAlchemy. |
| `database.py` | SQLAlchemy engine & session dependency. Enables SQLite foreign keys locally; switches cleanly to PostgreSQL via `DATABASE_URL`. |
| `models.py` | 7 relational ORM tables: `PG`, `User`, `MenuItem`, `MealRating`, `Complaint`, `ComplaintReply`, `SUSSurvey`. |
| `schemas.py` | Pydantic v2 request/response schemas for strict input validation (never exposes `password_hash`). |
| `security.py` | `bcrypt` hashing, short-lived JWT encode/decode, UTC helper, and unambiguous PG join-code generator (`EG-XXXXXX`). |
| `rate_limit.py` | In-memory sliding-window login rate limiter keyed by `(IP, email)` returning HTTP 429 + `Retry-After`. *(Note: on serverless platforms like Vercel, this limiter is per-instance and resets on cold starts — kept simple intentionally for the demo; use Redis for strict global rate limiting in large-scale production.)* |
| `deps.py` | Auth & RBAC dependencies (`get_current_user`, `require_approved_user`, `require_owner`, `require_active_resident`). |
| `escalation.py` | Pure escalation rules (3 days unresolved OR serious severity OR 3+ hygiene complaints from distinct residents in 7 days), grace period stages, and copyable text report builder. |
| `pdf_report.py` | Generates a formatted A4 PDF report using ReportLab with medical warning, PG details, complaint history, owner replies, and FSSAI filing instructions. |
| `seed.py` | Deterministic seed script creating the full demo PG dataset. |
| `routers/auth.py` | Owner signup (creates PG + code), resident signup (validates code/expiry, starts `pending`), login, `/api/auth/me`. |
| `routers/owner.py` | Owner PG details, code regeneration with optional expiry, resident listing/approve/reject/remove. |
| `routers/menu.py` | Weekly 7×4 menu view (with today highlighted) & owner bulk/single edit. |
| `routers/ratings.py` | Meal ratings (1–5 stars + optional comment), enforcing 1 rating per resident per meal per day (DB constraint + HTTP 409). |
| `routers/complaints.py` | Complaints & replies with strict privacy (resident = own only; owner = own PG only; 404 prevents ID probing). |
| `routers/escalation.py` | Send notice to owner, fetch text report, stream downloadable PDF, store FSSAI ticket number. |
| `routers/sus.py` | Standard 10-question Brooke (1996) SUS survey with automatic 0–100 score calculation and owner summary. |
| `routers/analytics.py` | Owner dashboard metrics (avg/meal, 14-day trend, distribution, open complaints, avg resolution time, pending approvals, avg SUS) & project Impact metrics. |
| `routers/demo.py` | Public demo status and reset endpoint (strictly disabled with HTTP 403 when `DEMO_MODE=false`). |

### Frontend (`frontend/src/`)
| Module | Purpose |
| --- | --- |
| `api/client.js` | Fetch wrapper adding Bearer JWT, formatting FastAPI errors, and downloading PDF blobs (`apiFetchBlob`). |
| `context/AuthContext.jsx` | Session management with automatic `/api/auth/me` validation on load. |
| `components/ProtectedRoute.jsx` | Enforces login, status-only trap for pending/rejected/removed accounts, and role routing. |
| `pages/LoginPage.jsx` | Sign-in form + conditional Demo Accounts card & Reset button (`DEMO_MODE=true`). |
| `pages/OwnerSignupPage.jsx` / `ResidentSignupPage.jsx` | Onboarding flows for owners (with optional code expiry) and residents (PG code check). |
| `pages/StatusPage.jsx` | Status-only screen for pending, rejected, and removed residents. |
| `pages/OwnerHomePage.jsx` | Tabs: Dashboard (Recharts), Impact, Residents & Join Code, Weekly Menu Editor, Complaints. |
| `pages/ResidentHomePage.jsx` | Tabs: Today's Meals & Ratings + Weekly Menu, My Complaints (+ Escalation), SUS Survey. |
| `components/ComplaintCard.jsx` | Badges, timestamps, reply thread, escalation notice/unlock buttons, FSSAI ticket display. |
| `components/EscalationModal.jsx` | Medical-help-first warning, no-auto-filing disclaimer, copyable text report, PDF download, FSSAI links/helpline, ticket number saver. |
| `components/OwnerDashboardPanel.jsx` | KPI cards + Recharts LineChart (14-day trend) & BarCharts (avg/meal, rating distribution). |
| `components/OwnerImpactPanel.jsx` | Evaluation metrics: Weekly Active Residents, Avg Resolution Time, SUS Score. |
| `components/SUSSurveyPanel.jsx` | 10-question Likert survey with instant calculated score & grade. |

---

## Local Setup & Run Commands

### 1. Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# backend/.env already exists locally; if cloning fresh:
cp .env.example .env
# Generate a random JWT_SECRET and paste into backend/.env:
python3 -c "import secrets; print(secrets.token_urlsafe(48))"

# Seed demo data (optional, already seeded locally)
python -m app.seed

# Run automated backend tests
pytest -v

# Start FastAPI server (http://localhost:8000 | Health: /health | Swagger: /docs)
uvicorn main:app --reload
```

### 2. Frontend
```bash
# If npm is not installed yet:
source ~/.nvm/nvm.sh && nvm install 20

cd frontend
cp .env.example .env   # sets VITE_API_URL=http://localhost:8000
npm install
npm run dev
# Opens at http://localhost:5173
```

### Deploying to Vercel + Neon PostgreSQL
See **[DEPLOY.md](./DEPLOY.md)** for full step-by-step Vercel dashboard deployment instructions, environment variable tables, Neon seeding, and troubleshooting.

### Switching to PostgreSQL
Update `DATABASE_URL` in `backend/.env` (no code changes needed — `postgres://` is automatically converted to `postgresql://`, and `psycopg[binary]` is already pinned in `backend/requirements.txt`):
```env
DATABASE_URL=postgresql://USER:PASSWORD@HOST/neondb?sslmode=require
```

---

## 5-Minute Live Demo Script (for VTU Mentors)

1. **0:00 – 0:45 | Problem & Login Screen**
   - Open `http://localhost:5173`. Explain the problem (students have no structured way to rate mess food or escalate unsafe hygiene).
   - Point out the Demo Mode accounts and **Reset demo data** button (controlled by `DEMO_MODE` in `.env`).
   - Click **Owner Demo** → **Sign in**.

2. **0:45 – 2:00 | Owner Dashboard, Impact & Approvals**
   - Walk through the **Dashboard** tab: KPI cards, 14-day rating trend (Recharts line chart), average rating per meal, and star distribution. Notice the dip around days 4–5 correlating with hygiene complaints and recovery afterward!
   - Switch to **Impact** tab: highlight the 3 project evaluation metrics (Weekly Active Residents `X/20`, Avg Resolution Time in hours, and Avg SUS Score `/100`).
   - Switch to **Residents** tab: show the PG join code (`EG-DEMO26`), optional expiry/regenerate control, and approve one of the 3 pending requests.

3. **2:00 – 3:00 | Resident Experience (Menu, Ratings & SUS)**
   - Sign out → click **Resident Demo** (`ananya@eatgood.demo`) → **Sign in**.
   - On **Menu & Ratings**: show today's highlighted meals and submit a live star rating + comment for Lunch (explain the 1-rating-per-meal-per-day constraint).
   - Switch to **SUS Survey**: explain the standard 10-question Brooke (1996) formula and show how it updates the owner's average score.

4. **3:00 – 4:30 | Hygiene Escalation & FSSAI Report**
   - Switch to **My Complaints**. Point to the serious hygiene complaint (#1) where the owner notice was sent 30h ago and the 24h grace period has ended.
   - Click **Escalate to Food Safety Authority**. Highlight:
     - The **medical help first** warning.
     - The honest disclaimer: **EatGood does NOT file automatically**.
     - Copy the pre-filled report text and click **Download PDF** to show the generated A4 ReportLab document.
     - Enter a sample ticket number (e.g. `FSSAI-2026-44102`) and click **Save ticket #**.
   - Sign back in as **Owner** → **Complaints** → show the ticket badge is now visible to the owner too.

5. **4:30 – 5:00 | Security & Architecture Q&A**
   - Show `README.md` Mermaid diagram and mention: bcrypt password hashing, short-lived JWTs, login rate limiting (HTTP 429), cross-PG tenant isolation, `.env`-only secrets, and `pytest` covering auth, RBAC, SUS, and all escalation rules.
