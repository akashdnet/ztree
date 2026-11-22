# Deployment Guide — Personal Graph (§17.3, T13.6)

This guide provides end-to-end instructions for deploying the **Personal Graph** application on free-tier, production-ready cloud services ($0 operational cost).

---

## 1. Architecture Overview ($0 / Free Tier)

| Component | Free-Tier Service | Free Allowance | Role |
| :--- | :--- | :--- | :--- |
| **Database** | [Neon Serverless PostgreSQL](https://neon.tech) | 0.5 GB storage, autoscaling | Managed PostgreSQL 15+ with `pg_trgm` |
| **Media Storage** | [Cloudflare R2](https://developers.cloudflare.com/r2/) | 10 GB storage, $0 egress | S3-compatible avatar & photo storage |
| **Backend API** | [Render](https://render.com) / [Koyeb](https://koyeb.com) / [Fly.io](https://fly.io) | Free web service container | FastAPI application (`--workers 1`) |
| **Frontend Web** | [Cloudflare Pages](https://pages.cloudflare.com) | Unlimited requests, global CDN | React 18 + Vite SPA |
| **Keep-Alive Cron** | GitHub Actions | 2,000 min/month | Best-effort `/health` ping preventing sleep |

---

## 2. Step 1: Database Setup (Neon PostgreSQL)

1. Create a free account at [neon.tech](https://neon.tech).
2. Create a new project:
   - **Name:** `personal-graph-db`
   - **Postgres version:** 15 or 16
   - **Region:** Nearest region (e.g., `Singapore (ap-southeast-1)` or `Frankfurt (eu-central-1)`).
3. Open the **SQL Console** in Neon and ensure the trigram extension is installed:
   ```sql
   CREATE EXTENSION IF NOT EXISTS pg_trgm;
   ```
4. In the Neon Dashboard, copy the **Pooled connection string**:
   ```
   postgresql://<username>:<password>@<endpoint>-pooler.<region>.aws.neon.tech/<dbname>?sslmode=require
   ```
   > **Important:** Always use the pooled connection string on serverless hosts to prevent connection limits.

---

## 3. Step 2: Media Storage Setup (Cloudflare R2)

1. Sign up or log in to the [Cloudflare Dashboard](https://dash.cloudflare.com).
2. Go to **R2** in the sidebar.
3. Click **Create bucket**:
   - **Bucket name:** `personal-graph-media`
   - **Location:** Automatic
4. Go to **Manage R2 API Tokens**:
   - Click **Create API Token**.
   - **Permissions:** `Object Read & Write`.
   - **Bucket scope:** Apply to `personal-graph-media`.
5. Save the generated credentials:
   - Account ID (`R2_ACCOUNT_ID`)
   - Access Key ID (`R2_ACCESS_KEY_ID`)
   - Secret Access Key (`R2_SECRET_ACCESS_KEY`)

---

## 4. Step 3: Backend Deployment (Render / Koyeb / Fly.io)

### Using Render (Docker Web Service)
1. Go to [dashboard.render.com](https://dashboard.render.com) -> **New** -> **Web Service**.
2. Connect your Git repository (`personal-graph`).
3. Set configuration:
   - **Runtime:** `Docker`
   - **Dockerfile Path:** `./backend/Dockerfile`
   - **Docker Context Directory:** `./backend`
   - **Instance Type:** `Free`
4. Add Environment Variables:
   ```env
   ENV=production
   DEBUG=false
   ENABLE_DOCS=false
   DATABASE_URL=postgresql://<user>:<pass>@<endpoint>-pooler.<region>.aws.neon.tech/<dbname>?sslmode=require
   JWT_SECRET=<generate-random-32-byte-hex-string>
   JWT_ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=15
   REFRESH_TOKEN_EXPIRE_DAYS=30
   CORS_ORIGINS=https://personal-graph.pages.dev
   STORAGE_BACKEND=r2
   R2_ACCOUNT_ID=<your-r2-account-id>
   R2_ACCESS_KEY_ID=<your-r2-access-key-id>
   R2_SECRET_ACCESS_KEY=<your-r2-secret-access-key>
   R2_BUCKET=personal-graph-media
   ```
5. Click **Deploy Web Service**.
6. On container startup, `alembic upgrade head` runs automatically.
7. Create your initial owner account by running the CLI command via the host terminal / SSH console:
   ```bash
   python -m app.cli create-owner --username admin --password <your-strong-password>
   ```

---

## 5. Step 4: Frontend Deployment (Cloudflare Pages)

1. In the Cloudflare Dashboard, navigate to **Workers & Pages** -> **Create application** -> **Pages**.
2. Connect your GitHub repository.
3. Configure build settings:
   - **Framework preset:** `Vite`
   - **Root directory:** `web`
   - **Build command:** `npm run build`
   - **Build output directory:** `dist`
4. Add Environment Variable:
   - `VITE_API_BASE_URL`: `https://your-backend-app.onrender.com`
5. Click **Save and Deploy**.
6. Cloudflare Pages automatically applies the security headers defined in `web/public/_headers` (Content-Security-Policy, X-Frame-Options, X-Content-Type-Options).

---

## 6. Step 5: Keep-Alive Cron (GitHub Actions)

Free backend containers (such as Render or Koyeb free tier) sleep after 15 minutes of inactivity. To keep your system warm during daytime hours without paying for a paid tier:

1. In your GitHub repository, go to **Settings** -> **Secrets and variables** -> **Actions**.
2. Click **New repository secret**:
   - **Name:** `BACKEND_HEALTH_URL`
   - **Value:** `https://your-backend-app.onrender.com/health`
3. The workflow file at `.github/workflows/keep-alive.yml` will automatically ping `/health` every 10 minutes between 08:00 and 00:00 Bangladesh Time (02:00 to 18:00 UTC).

---

## 7. Verification & Post-Deployment Checklist

1. **API Health Check:**
   Visit `https://your-backend-app.onrender.com/health`.
   Verify response is `{"status": "ok", "db": "connected", "version": "0.1.0"}`.
2. **Web Login:**
   Open your Cloudflare Pages URL (e.g., `https://personal-graph.pages.dev`).
   Log in with the single-owner credentials created in Step 3.
3. **Core Workflow Verification:**
   - Create a Person profile with a photo upload.
   - Establish a relationship.
   - Post a note with `@mentions` and money tracking.
   - Open **Settings** -> **Backup & Restore**:
     - Export an encrypted `.pgb` backup file.
     - Restore the backup in `merge` mode.
4. **Security Check:**
   Inspect HTTP response headers in browser DevTools to confirm `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and `Strict-Transport-Security` are active.
