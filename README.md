# Personal Graph (`personal-graph`)

> **Personal Intelligence, Mini-CRM & Decision Graph**
> A private, single-owner intelligence and decision analysis system.

## Overview

`personal-graph` is a private tool for mapping relationships, families, institutions, political circles, and daily notes into an interconnected graph. It provides analytical capabilities to infer latent connections, compute behavioral and reliability metrics, alert on signed-graph tensions (such as double agents), and simulate the outcome of decisions (conflict ripple, alliance payoff, mediator discovery, and financial risk radar).

## Architecture & Tech Stack

- **Backend:** Python 3.11+ with FastAPI, SQLAlchemy 2.0 (sync) + psycopg 3, Alembic, Pydantic v2, Argon2id & JWT auth, SlowAPI rate limiting, Pillow for image processing.
- **Database:** PostgreSQL 15+ with `pg_trgm` extension.
- **Graph Engine:** In-memory graph store with Dijkstra shortest/strongest path algorithms, closeness centrality, and Louvain community detection.
- **Frontend:** React 18 + TypeScript (strict) + Vite, React Flow (`@xyflow/react`), Tailwind CSS, Zustand, TanStack Query, and `react-i18next` (Bengali & English).
- **Storage:** Cloudflare R2 / S3-compatible storage with local filesystem fallback for development.

## Project Structure

```
personal-graph/
├─ PROJECT_SPEC.md            # Master specification document
├─ README.md                  # This file
├─ docker-compose.yml         # Local development PostgreSQL
├─ .github/workflows/ci.yml   # Continuous Integration pipeline
├─ docs/
│  ├─ PROGRESS.md             # Phase checklist and DoD verification tracker
│  ├─ DECISIONS.md            # Technical decision and ambiguity log
│  └─ DEPLOY.md               # Production deployment guide
├─ backend/                   # FastAPI backend service
└─ web/                       # React + TypeScript frontend
```

## Quick Start (Local Development)

### 1. Database Setup
Using Docker Compose:
```bash
docker compose up -d
```
Or use a local PostgreSQL 15+ service running on port 5432 with database `pg` and extension `pg_trgm`.

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -e .
alembic upgrade head
python -m app.cli seed
python -m app.cli create-owner --username owner
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup
```bash
cd web
npm install
npm run dev
```

Visit `http://localhost:5173` to access the application.
