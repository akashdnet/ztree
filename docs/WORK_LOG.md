# Project Work Log (কাজের লগ)

Chronological record of every system modification, database operation, and deployment step with exact timestamps.

---

### 2026-12-03

- **17:54 BST** — **Relaxed Family Group Membership Constraint (`f97a8e3`)**
  - Updated `validate_family_membership` in `backend/app/services/groups.py` so adding a person to a `family` group no longer requires an existing `family` relationship edge between members.
  - Updated `web/src/pages/GroupDetailPage.tsx` label to remove the "Family Validation enforced" warning.
  - Updated `backend/tests/test_groups.py` (7/7 tests passing) and recorded architectural change in `docs/DECISIONS.md`.

- **17:56 BST** — **Database Entity Cleanup (`d9a7356`)**
  - Added `reset-data` CLI command in `backend/app/cli.py`.
  - Cleared all previous test/demo records (`persons`, `relationships`, `relationship_history`, `institutions`, `person_institutions`, `family_groups`, `group_members`, `group_links`, `notes`, `note_mentions`, `suggestion_dismissals`, `dossier_cache`, `refresh_tokens`) and reset `sync_seq_global`.
  - Preserved the `owner` login account (`users`: 1) and reference seed datasets (`locations`: 567, `relation_types`: 32).

- **18:00 BST** — **Activity Log & Structured File Logging**
  - Created `activity_logs` database table (`backend/app/models/activity_log.py` + Alembic migration `0009_activity_logs`).
  - Implemented PII-scrubbed rotating file logger (`backend/app/core/logging_config.py` writing to `logs/app.log`) and automatic HTTP mutation audit recording (`backend/app/services/activity.py` + `RequestIdAndLoggingMiddleware`).
  - Added `/api/v1/activity-logs` endpoint (`backend/app/routers/activity.py`) and bilingual Activity Log UI (`web/src/pages/ActivityLogPage.tsx` at route `/activity`).

- **18:05 BST** — **Cloud Deployment Blueprint & Auto-Seed Readiness**
  - Updated `backend/Dockerfile` to run `python -m app.cli seed` idempotently right after `alembic upgrade head` on startup.
  - Added `render.yaml` Blueprint for 1-click free-tier Docker deployment of the FastAPI backend on Render.

- **19:03 BST** — **Production Live Deployment (Neon + Render + Cloudflare Pages)**
  - Provisioned Neon PostgreSQL (`personal-graph-db`, `ap-southeast-1`, `pg_trgm` enabled, pooled connection).
  - Deployed FastAPI backend (`personal-graph-api`) on Render at `https://personal-graph-api.onrender.com`.
  - Deployed React/Vite frontend (`ztree`) on Cloudflare Pages at `https://ztree-dkv.pages.dev` with `VITE_API_BASE_URL` pointing to Render.
  - Updated `web/public/_headers` CSP to allow `fonts.googleapis.com` and `fonts.gstatic.com` for `Noto Sans Bengali` and `Hind Siliguri`.

- **19:20 BST** — **Mobile Modal Responsiveness Fix**
  - Fixed flexbox vertical centering clipping (`items-center` pushing modal headers/top fields off-screen on mobile) across `PersonFormModal` and all 10 app modals by switching to `items-start sm:items-center` and viewport-bounded `max-h-[calc(100dvh-1rem)] sm:max-h-[90dvh]`.
  - Made `PersonFormModal` use a sticky non-scrolling header + scrollable form body, mobile-friendly input sizing (`text-sm sm:text-xs`), and a responsive `grid-cols-1 sm:grid-cols-12` layout for social profile rows with zero horizontal overflow.
  - Added `flex-wrap` to action button bars in `PeoplePage` and tightened mobile header margins in `Header.tsx`.

- **19:36 BST** — **Centralize Self (Ego) Selection in Settings**
  - Removed `is_self` checkbox from `PersonFormModal.tsx` and the "Set as Self (Ego)" button from `ProfileHeader.tsx` (preserving only the read-only `Ego` badge).
  - Added optional `is_self` filter to `GET /api/v1/persons` in `backend/app/routers/persons.py`.
  - Added the **Owner Self (Ego) Node** selector card in `SettingsPage.tsx` so Ego can only be inspected and updated from Settings.




