**````markdown**

**# PROJECT\_SPEC.md — Personal Intelligence, Mini-CRM \& Decision Graph**



**> \*\*Codename:\*\* `personal-graph`**

**> \*\*Spec version:\*\* 1.0 · \*\*Audience:\*\* an AI coding agent (and the human owner who supervises it)**

**> \*\*Language of this file:\*\* English. Domain terms appear in Bengali in parentheses where it helps.**



**---**



**## 0. HOW TO USE THIS DOCUMENT (READ FIRST — AI AGENT RULES)**



**You are acting as a \*\*senior software engineer\*\* building this project from scratch, step by step.**



**### 0.1 Hard rules**

**1. \*\*Read this entire file before writing any code.\*\***

**2. Work \*\*one Phase at a time\*\* (Section 18). \*\*Never start Phase N+1 until Phase N's "Definition of Done" (DoD) is fully satisfied.\*\***

**3. Within a phase, do tasks \*\*in order\*\*. After each task: run tests/linters, then make a git commit `phase<N>/<task-id>: <message>`.**

**4. At the end of every phase: run the full test suite, update `docs/PROGRESS.md` (tick the checklist, list deviations), and \*\*stop and report\*\* to the owner with a short summary + how to verify manually.**

**5. \*\*Do not invent features\*\* not in this spec. If something is ambiguous, pick the simplest option consistent with the spec, and record it in `docs/DECISIONS.md` (date, question, choice, reason).**

**6. \*\*Zero-budget rule ($0):\*\* only free-tier or open-source services. Never add a paid dependency, paid API, or anything requiring a credit card beyond what Section 2 lists.**

**7. \*\*No secrets in git.\*\* Use environment variables; commit only `.env.example`.**

**8. \*\*All tunable numbers\*\* (weights, thresholds, limits) live in `backend/app/core/constants.py`. Never hard-code them inline in algorithms.**

**9. \*\*Every write path must respect the sync conventions\*\* in Section 3 (UUID, `updated\_at`, `deleted\_at`, `sync\_seq`). Never hard-delete synced entities.**

**10. \*\*Every inference/prediction is a suggestion with `confidence` and `evidence`\*\*, never stated as fact in the UI or API.**

**11. Write tests for business rules and algorithms (Section 19). A phase is not done without them.**

**12. Keep functions small and typed (Python type hints, TypeScript strict). Lint must pass (`ruff`, `eslint`).**



**### 0.2 Phase roadmap (summary)**



**| Phase | Name | Output |**

**|---|---|---|**

**| 0 | Repo, tooling \& spikes | Monorepo, Docker Postgres, Bengali-search spike verified |**

**| 1 | Backend foundation | FastAPI, DB, Alembic, auth, owner CLI, sync trigger |**

**| 2 | Locations \& Bengali text | Seeded BD locations, `bn\_text` utils, location search API |**

**| 3 | Persons | CRUD, Ego node, duplicate check, photo, bulk import, quick-add |**

**| 4 | Relationships \& Institutions | Relation catalog, bidirectional edges, institution links |**

**| 5 | Family groups | Groups, sub-groups, move, validation, group links, other group kinds |**

**| 6 | Notes \& Feed | Notes, mentions, ranking, profile sort, `/status` feed |**

**| 7 | Search | Location search + Omni search with snippets |**

**| 8 | Web app core | React app: login, people, profile, notes, feed, search, groups |**

**| 9 | Graph engine \& visualization | Graph store, path finder, ego API, 4 graph modes |**

**| 10 | Suggestions \& link prediction | Auto-suggest, family inference, Adamic-Adar, dismiss |**

**| 11 | Signed graph, behavior \& dossier | Alerts, metrics, time-pattern, merge, rule-based dossier |**

**| 12 | Decision engine | Conflict/Alliance ripple, financial radar, mediator finder |**

**| 13 | Backup, sync API \& hardening | Encrypted backup/restore, sync push/pull, deploy, perf |**

**| 14 | (Later) Mobile app | React Native + Expo + SQLite |**

**| 15 | (Later) LLM \& semantic matching | Optional, pluggable |**



**---**



**## 1. PRODUCT SUMMARY**



**A \*\*private, single-owner\*\* web (later mobile) application. The owner records people they know (and people around them), their families, institutions, social/political circles, and daily notes. These are stored as an \*\*interconnected graph\*\*. The system then \*\*analyses\*\* the data to infer hidden relationships, estimate behavior/risk, and \*\*simulate the possible gain/loss of a decision\*\* (e.g., "what happens if I get into a conflict with X?").**



**### 1.1 Key requirements (condensed from the owner's brief)**

**- \*\*Single user (the owner)\*\*. No public signup, no multi-user sharing.**

**- \*\*Scale:\*\* \~10,000 persons, their relationships, family groups, institutions, \*\*100,000+ notes\*\* must feel fast.**

**- \*\*$0 budget\*\*, 100% free tier \& open source.**

**- \*\*Mobile-ready backend:\*\* versioned REST (`/api/v1/...`), JWT auth. Offline-first + delta sync is designed into the schema now; the mobile app comes later.**

**- \*\*In-app encrypted backup/restore\*\* (AES-256, password-based).**

**- \*\*Core entities:\*\* Person (with Ego node `is\_self`), Relationship (5 categories), Institution, Family Group (+ sub-groups, group links, political circle, friend gang), Note (priority, category, mentions, amount, follow-up).**

**- \*\*Facebook-style `/status` feed\*\* with time-boosted ranking and cursor-based infinite scroll.**

**- \*\*Search:\*\* location-based (Bengali/English, tolerant to spelling) and global omni-box (names, phones, locations, note contents, relationship notes) with highlighted snippets.**

**- \*\*Intelligence:\*\* auto-suggestions, link prediction, signed-graph alerts, behavioral metrics, evidence-backed dossier, decision simulators.**

**- \*\*Visualization:\*\* progressive ego graph, category colors, 4 graph modes.**



**### 1.2 Non-goals (do NOT build)**

**- Multi-user, roles, sharing, public pages.**

**- Paid services, LLM calls, vector search (deferred to Phase 15).**

**- Social-media scraping or contact import from third parties.**

**- End-to-end encryption (breaks server-side search/analytics; see §17).**



**---**



**## 2. TECH STACK \& DECISIONS**



**| Concern | Choice |**

**|---|---|**

**| Backend | \*\*Python 3.11+, FastAPI\*\*, \*\*SQLAlchemy 2.x (sync)\*\* + \*\*psycopg 3\*\*, \*\*Alembic\*\*, Pydantic v2 |**

**| Database | \*\*PostgreSQL 15+\*\* (local Docker for dev; \*\*Neon\*\* or \*\*Supabase\*\* free tier in prod). Extensions: `pg\_trgm` (required). `vector` is \*\*deferred\*\*. |**

**| Auth | Argon2id (`argon2-cffi`), JWT via `PyJWT` (HS256), refresh-token rotation, optional TOTP (`pyotp`) |**

**| Graph | Own lightweight in-memory adjacency (dict) + `heapq` Dijkstra. `networkx` imported lazily \*\*only\*\* for community detection. |**

**| Image storage | \*\*Cloudflare R2\*\* (S3 API via `boto3`), `Pillow` for server-side recompression |**

**| Rate limit | `slowapi` |**

**| Web | \*\*React 18 + Vite + TypeScript (strict)\*\*, \*\*React Flow\*\* (`@xyflow/react`), Zustand, TanStack Query, React Router, `react-i18next`, Tailwind CSS |**

**| Web hosting | Cloudflare Pages |**

**| Backend hosting | Render / Koyeb / Fly.io free tier (Dockerfile provided) |**

**| Tests | `pytest`, `pytest-cov`; `vitest` + Testing Library |**

**| Mobile (Phase 14) | React Native + Expo, `expo-sqlite`, Skia/SVG graph |**

**| CI | GitHub Actions (free) |**



**### 2.1 Spec additions (deliberate improvements over the raw brief)**

**These were not literally in the brief; they are needed for correctness. Keep them.**

**1. \*\*`relationships` is ONE row per pair/type\*\* with direction-aware roles, instead of two mirrored rows with `pair\_id`. This satisfies "bi-directional, synced both sides" without duplicate/inconsistent data. No `pair\_id` column.**

**2. \*\*`persons.gender`\*\* (needed for family inference labels: father/mother, uncle types).**

**3. \*\*`relation\_types` catalog\*\* (needed for inverse roles, signs, family inference).**

**4. \*\*`notes.money\_direction`\*\* (`receivable`/`payable`) (needed for Financial Risk Radar).**

**5. \*\*`notes.rank\_ts`\*\* (stored ranking timestamp enabling cursor pagination of the Time-Boosted feed).**

**6. \*\*`family\_groups.anchor\_person\_id`\*\* (sub-group "Brother X's family" suggestions).**

**7. \*\*`relationship\_history`\*\* (server-side append-only log; needed for Loyalty Volatility, Influence Velocity, defection signals).**

**8. \*\*`sync\_seq`\*\* server-assigned monotonic column (clock-skew-proof delta sync).**

**9. \*\*Semantic (pgvector) note matching is deferred\*\* (Phase 15). Dossier is \*\*rule-based\*\* now.**



**---**



**## 3. ARCHITECTURE \& CONVENTIONS**



**### 3.1 High-level**

**```**

**\[Web (React)] ──HTTPS/JSON──▶ \[FastAPI /api/v1] ──▶ \[PostgreSQL (Neon)]**

&#x20;                                  **│**                      

&#x20;                                  **├──▶ \[Cloudflare R2] (photos)**

&#x20;                                  **└──▶ \[In-memory GraphStore] (rebuilt from DB, version-checked)**

**(Later) \[Mobile + SQLite] ◀──sync push/pull──▶ \[FastAPI]**

**```**

**Layering inside backend: `routers` (HTTP only) → `services` (business rules) → `models` (ORM). \*\*No business logic in routers.\*\* Algorithms in `app/graph` and `app/services/intel` are \*\*pure functions\*\* over plain data structures, so they can be unit-tested without a DB and later ported to TypeScript for offline use.**



**### 3.2 Universal entity conventions ("SyncMixin")**

**Every synced table has:**



**| Column | Type | Rule |**

**|---|---|---|**

**| `id` | `uuid` PK | \*\*Client-generated\*\* (UUIDv7 preferred, any valid UUID accepted). Server generates if absent. |**

**| `created\_at` | `timestamptz` | UTC |**

**| `updated\_at` | `timestamptz` | Set by the writer. Server clamps to `now()` if > `now()+5min`. Used for Last-Write-Wins. |**

**| `deleted\_at` | `timestamptz` null | \*\*Soft delete.\*\* Never `DELETE` rows of synced tables. All reads filter `deleted\_at IS NULL` unless explicitly told otherwise. |**

**| `sync\_seq` | `bigint` | Assigned by DB trigger from global sequence `sync\_seq\_global` on every INSERT/UPDATE. Indexed. Clients pull by `sync\_seq > cursor`. |**



**\*\*Synced entities:\*\* `persons, institutions, person\_institutions, relationships, family\_groups, group\_members, group\_links, notes, suggestion\_dismissals`.**



**\*\*Not synced (server-derived/server-only):\*\* `note\_mentions, relationship\_history, dossier\_cache, locations, relation\_types, users, refresh\_tokens`.**



**\*\*SQLite/portability rules (mobile-ready):\*\* enums are `text` + `CHECK` constraints (no native PG enums); arrays only for `persons.phones` and `locations.aliases` (stored as JSON text in SQLite); timestamps are ISO-8601 UTC strings on the wire; money is `numeric(14,2)` (string on the wire).**



**### 3.3 API conventions**

**- Base path `/api/v1`. JSON only. `snake\_case` fields.**

**- Auth header: `Authorization: Bearer <access\_token>`. Every route except `/auth/login`, `/auth/refresh`, `/health` requires auth.**

**- \*\*Error shape:\*\* `{"error": {"code": "string\_code", "message": "human text", "details": {...}}}` with correct HTTP status (400, 401, 403, 404, 409, 422, 429, 500).**

**- \*\*Pagination:\*\* list endpoints use \*\*cursor\*\* pagination: `?limit=50\&cursor=<opaque>`; response `{"items": \[...], "next\_cursor": "..."|null}`. Cursor = base64url(JSON of sort key + id). Max `limit` 200.**

**- \*\*Idempotent create:\*\* `POST` accepts optional `id`; if the id exists, return the existing resource with 200 (not 409) when payload is identical, else 409.**

**- `PATCH` = partial update; server sets `updated\_at=now()` unless client sends `updated\_at` (sync path only).**

**- Dates: `date` = `YYYY-MM-DD`; datetimes = ISO-8601 with `Z`.**



**### 3.4 Auth design**

**- Single owner account created \*\*only\*\* via CLI: `python -m app.cli create-owner --username X` (prompts for password; min 12 chars). \*\*No signup endpoint.\*\* `users` table must never hold more than 1 row (enforce in CLI + service).**

**- `POST /auth/login` → `{access\_token (15 min), refresh\_token (30 days), token\_type}`; requires `totp` if 2FA enabled.**

**- Refresh tokens are random 256-bit, stored \*\*hashed (SHA-256)\*\* in `refresh\_tokens`, \*\*rotated on each use\*\*; reuse of a rotated token revokes all tokens.**

**- Login rate limit: 5/min/IP + progressive lockout (after 10 failures → 15 min).**

**- Password hashing: Argon2id with library defaults (or stronger).**



**---**



**## 4. REPOSITORY STRUCTURE**



**```**

**personal-graph/**

**├─ PROJECT\_SPEC.md**

**├─ README.md**

**├─ docker-compose.yml            # local postgres only**

**├─ .github/workflows/ci.yml**

**├─ docs/**

**│  ├─ PROGRESS.md                # phase checklist (agent updates)**

**│  ├─ DECISIONS.md               # ambiguity log**

**│  └─ DEPLOY.md**

**├─ backend/**

**│  ├─ pyproject.toml**

**│  ├─ Dockerfile**

**│  ├─ .env.example**

**│  ├─ alembic.ini**

**│  ├─ alembic/versions/**

**│  ├─ app/**

**│  │  ├─ main.py**

**│  │  ├─ cli.py**

**│  │  ├─ core/        config.py, constants.py, db.py, security.py, deps.py, errors.py, pagination.py**

**│  │  ├─ models/      (one file per entity + mixins.py)**

**│  │  ├─ schemas/     (Pydantic in/out)**

**│  │  ├─ routers/     auth, persons, relationships, institutions, groups, notes, feed, search,**

**│  │  │               suggestions, graph, intel, decision, backup, sync, media, locations, health**

**│  │  ├─ services/    persons, relationships, family\_rules, groups, notes, feed, search, media,**

**│  │  │               backup, sync, duplicates**

**│  │  │  └─ intel/    suggestions, link\_prediction, family\_inference, signed\_graph, behavior,**

**│  │  │               time\_patterns, dossier, decision, financial**

**│  │  ├─ graph/       store.py, algorithms.py (Dijkstra, BFS, centrality, communities)**

**│  │  ├─ utils/       bn\_text.py, phone.py, uuid7.py, mentions.py**

**│  │  └─ seeds/       bd\_locations.json, relation\_types.json, load.py**

**│  ├─ scripts/        seed\_demo.py (10k persons/100k notes), bench.py**

**│  └─ tests/**

**├─ web/**

**│  ├─ package.json, vite.config.ts, tailwind.config.ts**

**│  └─ src/**

**│     ├─ api/ (client.ts, hooks), store/, i18n/ (bn.json, en.json)**

**│     ├─ components/, pages/, features/{persons,notes,groups,graph,search,intel,decision,settings}**

**│     └─ lib/ (graph algorithms later ported here)**

**└─ mobile/                       # placeholder README only until Phase 14**

**```**



**---**



**## 5. DATA MODEL**



**> Column lists below are authoritative. Implement via SQLAlchemy models + Alembic migrations. Text enums use `CHECK`. All FKs index automatically where listed. "SM" = SyncMixin columns (§3.2) included.**



**### 5.1 Reference tables (seeded, read-only, not synced per-row)**



**\*\*`locations`\*\***

**| col | type | notes |**

**|---|---|---|**

**| id | int PK | \*\*stable ids stored in seed file; never renumber\*\* |**

**| level | text CHECK in (`division`,`district`,`upazila`) | |**

**| parent\_id | int FK locations null | district→division, upazila→district |**

**| name\_bn | text | e.g. "ঢাকা" |**

**| name\_en | text | e.g. "Dhaka" |**

**| aliases | text\[] | alt spellings: "Chattogram","Chittagong","চট্টগ্রাম","চিটাগাং","Cumilla","Comilla" … |**

**| search\_text | text | `fold(name\_bn) + ' ' + fold(name\_en) + ' ' + fold(aliases)` |**

**Indexes: GIN `search\_text gin\_trgm\_ops`; btree `(level)`, `(parent\_id)`.**



**\*\*`relation\_types`\*\* (see §6.1 for the seed): `code` PK, `category`, `label\_bn`, `label\_en`, `inverse\_code`, `is\_symmetric` bool, `family\_kind` (`blood`/`marital`/null), `sign` smallint (+1/−1).**



**### 5.2 Core tables**



**\*\*`users`\*\*: `id uuid PK`, `username unique`, `password\_hash`, `totp\_secret null`, `totp\_enabled bool`, `failed\_logins int`, `locked\_until null`, `created\_at`.**

**\*\*`refresh\_tokens`\*\*: `id uuid`, `user\_id`, `token\_hash unique`, `expires\_at`, `revoked\_at null`, `replaced\_by null`, `created\_at`, `user\_agent null`.**



**\*\*`persons`\*\* (SM)**

**| col | type | notes |**

**|---|---|---|**

**| full\_name | text NOT NULL | |**

**| surname | text | পদবি/বংশ |**

**| nickname | text | |**

**| gender | text CHECK (`male`,`female`,`other`,`unknown`) default `unknown` | |**

**| phones | text\[] default `{}` | normalized (§7.3) |**

**| photo\_key | text null | R2 object key (512px webp) |**

**| photo\_thumb\_key | text null | 128px webp |**

**| occupation | text | পেশা |**

**| birth\_year | smallint null | আনুমানিক জন্মসাল; check 1900..current year |**

**| address\_detail | text | বিস্তারিত ঠিকানা |**

**| division\_id, district\_id, upazila\_id | int FK locations null | \*\*denormalized\*\*: selecting upazila auto-fills district \& division; validate consistency |**

**| para\_village | text | পাড়া/গ্রাম (free text) |**

**| is\_self | bool default false | Ego node |**

**| merged\_into\_id | uuid null | set when merged (also soft-deleted) |**

**| search\_text | text | folded concat of name, surname, nickname, occupation, address\_detail, para\_village |**

**Indexes: \*\*unique partial\*\* `(is\_self) WHERE is\_self AND deleted\_at IS NULL`; GIN `search\_text gin\_trgm\_ops`; GIN `phones`; btree `division\_id`, `district\_id`, `upazila\_id`, `sync\_seq`, `(updated\_at)`.**

**Rules: exactly \*\*one\*\* `is\_self` person; cannot be deleted/merged away; cannot be un-set except by designating another.**



**\*\*`institutions`\*\* (SM): `name NOT NULL`, `name\_en null`, `type` CHECK (`bank`,`govt\_office`,`school`,`hospital`,`business`,`ngo`,`other`), `phone null`, `address\_detail`, location ids (3), `para\_village`, `note`, `search\_text`.**



**\*\*`person\_institutions`\*\* (SM): `person\_id FK`, `institution\_id FK`, `designation text`, `is\_current bool default true`, `joined\_year smallint null`, `left\_year smallint null`, `note`.**

**CHECK: `left\_year IS NULL OR joined\_year IS NULL OR left\_year >= joined\_year`; if `is\_current` then `left\_year IS NULL`. Unique partial `(person\_id, institution\_id, designation, joined\_year) WHERE deleted\_at IS NULL`.**



**\*\*`relationships`\*\* (SM)**

**| col | type | notes |**

**|---|---|---|**

**| person\_a\_id, person\_b\_id | uuid FK | \*\*CHECK `person\_a\_id < person\_b\_id`\*\* (canonical order; service swaps \& inverts type automatically) |**

**| category | text CHECK (`family`,`social`,`power`,`business`,`conflict`) | must equal `relation\_types\[type\_code].category` |**

**| type\_code | text FK relation\_types | role of \*\*A toward B\*\* ("A is the {type\_code} of B"); B's role = `inverse\_code` |**

**| strength | smallint CHECK 1..5 | |**

**| status | text CHECK (`active`,`strained`,`ended`) default `active` | |**

**| custom\_label | text null | e.g. "ডান হাত", "ভায়রা ভাই" |**

**| note | text null | detailed definition of the relationship |**

**| since\_year | smallint null | |**

**| search\_text | text | folded `custom\_label + note` |**

**Unique partial: `(person\_a\_id, person\_b\_id, type\_code) WHERE deleted\_at IS NULL`. Multiple rows per pair are allowed (multi-category: friend \*\*and\*\* business partner). Indexes on `person\_a\_id`, `person\_b\_id`, `category`.**



**\*\*`relationship\_history`\*\* (server-only): `id bigserial`, `relationship\_id uuid`, `at timestamptz`, `field` CHECK (`created`,`status`,`strength`,`deleted`,`restored`), `old\_value text`, `new\_value text`. Written by the relationship service on every create/update/delete \*\*including via sync push\*\*.**



**\*\*`family\_groups`\*\* (SM)**

**| col | notes |**

**|---|---|**

**| name NOT NULL | e.g. "ঢাকার নবাব" |**

**| kind | CHECK (`family`,`political\_circle`,`friend\_gang`) |**

**| parent\_group\_id uuid null | sub-group → parent. Only allowed for `kind='family'`; child inherits kind. \*\*Max depth 3.\*\* |**

**| root\_group\_id uuid | denormalized root of the tree (= own id for roots) |**

**| anchor\_person\_id uuid null | for sub-groups named after a person (e.g., brother) |**

**| division\_id, district\_id, upazila\_id, para\_village | location |**

**| note, search\_text | |**



**\*\*`group\_members`\*\* (SM): `group\_id`, `person\_id`, `root\_group\_id` (denormalized), `role\_label null`, `note null`.**

**Unique partial \*\*`(root\_group\_id, person\_id) WHERE deleted\_at IS NULL`\*\* → a person has \*\*at most one direct membership per group tree\*\* (this is what makes "move, don't duplicate" work).**

**\*Effective members of group G\* = direct members of G ∪ direct members of all G's descendants.**



**\*\*`group\_links`\*\* (SM): `from\_group\_id`, `to\_group\_id`, `link\_type` CHECK (`in\_laws`,`maternal`,`paternal\_branch`,`branch`,`other`), `note`. CHECK `from<>to`. Unique partial `(from\_group\_id,to\_group\_id)`.**

**Meaning: "`from` is the {in-laws/maternal/…} of `to`". Display label bilingual: শ্বশুরবাড়ি / মামাবাড়ি / বংশের শাখা / অন্যান্য.**



**\*\*`notes`\*\* (SM)**

**| col | notes |**

**|---|---|**

**| person\_id / institution\_id / group\_id | \*\*exactly one\*\* non-null (CHECK) |**

**| body text NOT NULL | may contain mention tokens (§8.4) |**

**| priority | CHECK (`normal`,`important`,`urgent`) default `normal` |**

**| category | CHECK (`general`,`meeting`,`money`,`family`,`followup`) default `general` |**

**| is\_pinned bool, is\_resolved bool, resolved\_at null | |**

**| sentiment smallint CHECK −1..1 default 0 | −1 negative, 0 neutral, +1 positive |**

**| due\_date date null | follow-up date |**

**| amount numeric(14,2) null, money\_direction text null CHECK (`receivable`,`payable`) | CHECK `amount IS NULL OR money\_direction IS NOT NULL`. `receivable` = the \*\*target person owes the owner\*\*; `payable` = \*\*owner owes the target\*\*. Currency: BDT only. |**

**| rank\_ts timestamptz NOT NULL | stored feed rank (§8.5), server-computed |**

**| search\_text | folded plain text of body |**

**Indexes: `(person\_id, is\_pinned, ...)`, \*\*`(rank\_ts DESC, id DESC)`\*\*, `(created\_at DESC, id DESC)`, partial `(priority) WHERE NOT is\_resolved AND priority IN ('important','urgent')`, GIN `search\_text gin\_trgm\_ops`, `(due\_date)`, `(category)`.**



**\*\*`note\_mentions`\*\* (derived, rebuilt from body on every note write): `note\_id`, `person\_id`, PK(both). Index `person\_id`.**



**\*\*`suggestion\_dismissals`\*\* (SM): `kind text`, `key text UNIQUE` (§11.6), `payload jsonb`.**



**\*\*`dossier\_cache`\*\*: `person\_id PK`, `input\_hash text`, `algo\_version int`, `content jsonb`, `generated\_at`.**



**### 5.3 Trigger (create in Alembic migration)**

**```sql**

**CREATE SEQUENCE IF NOT EXISTS sync\_seq\_global;**

**CREATE OR REPLACE FUNCTION set\_sync\_seq() RETURNS trigger AS $$**

**BEGIN NEW.sync\_seq := nextval('sync\_seq\_global'); RETURN NEW; END; $$ LANGUAGE plpgsql;**

**-- for each synced table T:**

**CREATE TRIGGER trg\_T\_sync BEFORE INSERT OR UPDATE ON T FOR EACH ROW EXECUTE FUNCTION set\_sync\_seq();**

**```**



**---**



**## 6. SEED DATA**



**### 6.1 `relation\_types.json` (seed exactly this; extend only via DECISIONS.md)**



**`sign`: +1 except Conflict = −1. "A is the X of B" semantics.**



**| code | category | bn | en | inverse\_code | symmetric | family\_kind |**

**|---|---|---|---|---|---|---|**

**| parent | family | পিতা/মাতা | Parent | child | no | blood |**

**| child | family | সন্তান | Child | parent | no | blood |**

**| spouse | family | স্বামী/স্ত্রী | Spouse | spouse | yes | marital |**

**| sibling | family | ভাই/বোন | Sibling | sibling | yes | blood |**

**| grandparent | family | দাদা/দাদি/নানা/নানি | Grandparent | grandchild | no | blood |**

**| grandchild | family | নাতি/নাতনি | Grandchild | grandparent | no | blood |**

**| uncle\_aunt | family | চাচা/ফুফু/মামা/খালা | Uncle/Aunt | nephew\_niece | no | blood |**

**| nephew\_niece | family | ভাতিজা/ভাগনে/ভাতিজি/ভাগনি | Nephew/Niece | uncle\_aunt | no | blood |**

**| cousin | family | চাচাতো/মামাতো/ফুফাতো/খালাতো ভাই-বোন | Cousin | cousin | yes | blood |**

**| parent\_in\_law | family | শ্বশুর/শাশুড়ি | Parent-in-law | child\_in\_law | no | marital |**

**| child\_in\_law | family | জামাই/পুত্রবধূ | Child-in-law | parent\_in\_law | no | marital |**

**| sibling\_in\_law | family | ভায়রা/শ্যালক/ননদ/দেবর… | Sibling-in-law | sibling\_in\_law | yes | marital |**

**| other\_relative | family | অন্যান্য আত্মীয় | Other relative | other\_relative | yes | null |**

**| friend | social | বন্ধু | Friend | friend | yes | |**

**| classmate | social | সহপাঠী/ব্যাচমেট | Classmate/Batchmate | classmate | yes | |**

**| neighbor | social | প্রতিবেশী | Neighbor | neighbor | yes | |**

**| acquaintance | social | পরিচিত | Acquaintance | acquaintance | yes | |**

**| leader | power | নেতা | Leader | follower | no | |**

**| follower | power | কর্মী/অনুসারী | Follower | leader | no | |**

**| patron | power | আশ্রয়দাতা | Patron | dependent | no | |**

**| dependent | power | আশ্রিত | Dependent | patron | no | |**

**| boss | power | বস | Boss | subordinate | no | |**

**| subordinate | power | অধস্তন/ডান হাত | Subordinate | boss | no | |**

**| partner | business | পার্টনার | Partner | partner | yes | |**

**| colleague | business | সহকর্মী | Colleague | colleague | yes | |**

**| broker | business | দালাল/ব্রোকার | Broker | client | no | |**

**| client | business | ক্লায়েন্ট | Client | broker | no | |**

**| creditor | business | পাওনাদার | Creditor | debtor | no | |**

**| debtor | business | দেনাদার | Debtor | creditor | no | |**

**| rival | conflict | প্রতিপক্ষ | Rival | rival | yes | |**

**| enemy | conflict | শত্রু | Enemy | enemy | yes | |**

**| dispute | conflict | দ্বন্দ্ব | Dispute | dispute | yes | |**



**Display helper (frontend \& backend): gendered family labels by \*\*gender of the person holding the role\*\* (e.g., `parent`+male → পিতা, female → মাতা; `uncle\_aunt` label from side+gender, see §11.2).**



**### 6.2 `bd\_locations.json`**

**- Source: an \*\*open-source Bangladesh geo dataset\*\* (e.g., GitHub `nuhil/bangladesh-geocode`, MIT) giving Bengali + English names. Download once, transform into the project's format, \*\*commit the generated JSON\*\* (so no runtime network dependency).**

**- Expected counts: 8 divisions, 64 districts, ≈495 upazilas. If the source differs slightly, log the real numbers in `docs/DECISIONS.md`; \*\*do not fail\*\* on small differences.**

**- Manually add `aliases` for common alternate spellings: Chattogram/Chittagong/চিটাগাং, Cumilla/Comilla, Barishal/Barisal, Bogura/Bogra, Jashore/Jessore, Cox's Bazar/Coxs Bazar/কক্সবাজার, Narayanganj/নারায়ণগঞ্জ, Mymensingh/ময়মনসিংহ, Sylhet/সিলেট, Rajshahi, Khulna, Rangpur, Dhaka (ঢাকা)… and Bengali variants (e.g., "বরিশাল/বরিশাল", "যশোর/জশোর").**

**- Seed loader `app/seeds/load.py` is \*\*idempotent\*\* (upsert by id) and runs via `python -m app.cli seed`.**



**---**



**## 7. BENGALI TEXT \& NORMALIZATION (`app/utils/bn\_text.py`)**



**This module is the foundation of tolerant search. \*\*Implement first (Phase 2) with heavy unit tests.\*\***



**### 7.1 `normalize(text) -> str` (applied before storing/searching)**

**1. `unicodedata.normalize("NFC", text)` (note: NFC \*decomposes\* `ড়ঢ়য়` into base + nukta `়` — that is the canonical form we use).**

**2. Remove ZWJ/ZWNJ (`U+200D`, `U+200C`), zero-width space `U+200B`, BOM.**

**3. Convert Bengali digits `০-৯` → `0-9`.**

**4. Collapse whitespace, strip.**



**### 7.2 `fold(text) -> str` (phonetic/loose key; \*\*length-preserving\*\*, 1 char → 1 char)**

**Apply `normalize` first, then \*\*per-code-point\*\* mapping:**

**- Latin → lowercase.**

**- `ণ→ন`, `শ→স`, `ষ→স`, `ী→ি`, `ূ→ু`, `ঈ→ই`, `ঊ→উ`, `য→জ` (U+09AF→U+099C), `ৎ→ত`, `ঢ→ড`? \*\*no\*\* (keep), `ঁ→ং`? \*\*no\*\* (keep).**

**- Do \*\*not\*\* delete characters (so snippet offsets from `fold(x)` map 1:1 onto `normalize(x)`).**

**- English-side loose key `fold\_latin(text)`: lowercase; strip non-alphanumerics; `ph→f`, `z→j`, `w→v`, `q→k`; drop `h` when it follows one of `s c t d g b k p`; collapse repeated letters (`ll→l`). (Different length is fine — used only for location/name key matching, not for snippets.)**

**- `search\_key(text)` = `fold(normalize(text))` — stored in `search\_text` columns; queries are transformed the same way.**



**### 7.3 Phone normalization (`app/utils/phone.py`)**

**Strip spaces/dashes/parentheses; convert Bengali digits; `01XXXXXXXXX` → `+8801XXXXXXXXX`; `8801…` → `+8801…`; `008801…` → `+8801…`. Valid BD mobile regex after normalization: `^\\+8801\[3-9]\\d{8}$`. Other numbers (landline/international): keep cleaned digits with leading `+` if present; do not reject. Duplicates inside one person removed.**



**### 7.4 Spike (Phase 0) — \*\*must verify before relying on it\*\***

**On the real target Postgres (Neon) confirm that `pg\_trgm` produces non-empty trigrams for Bengali: `SELECT show\_trgm('বাংলাদেশ');`. If the DB locale is `C` and trigrams are empty/incorrect, \*\*fallback\*\*: store an extra column `search\_ngrams text` containing space-separated character trigrams generated in Python from `search\_key`, and query with `LIKE`/GIN on `to\_tsvector('simple', ...)`. Record the result in `docs/DECISIONS.md`.**



**---**



**## 8. BUSINESS RULES**



**### 8.1 Person**

**- Create requires only `full\_name`. Location: if `upazila\_id` given → auto-fill `district\_id`, `division\_id`; if `district\_id` given → fill division; reject inconsistent combos (422).**

**- Exactly one `is\_self` person. First run: `python -m app.cli create-owner` also creates the Ego person (name = username by default, editable). `is\_self` cannot be set via normal PATCH except `POST /persons/{id}/set-self` (swaps flag atomically).**

**- \*\*Soft delete\*\* of a person cascades (soft) to: their relationships, person\_institutions, group\_members, notes whose target is them. Restore endpoint `POST /persons/{id}/restore` reverses cascades done at the same timestamp.**

**- \*\*Photo:\*\* `POST /persons/{id}/photo` multipart (≤5 MB, JPEG/PNG/WebP). Server re-encodes with Pillow: max 512px longest side WebP q=75 (target ≤100 KB) + 128px thumb; stores to R2 keys `photos/<person\_id>/<random>.webp`, `thumbs/...`; deletes the old objects. Responses include `photo\_url`/`photo\_thumb\_url` = \*\*presigned GET URL\*\* (expiry aligned to 6-hour buckets so URLs stay cache-stable). Strip EXIF.**



**### 8.2 Duplicate detection (`services/duplicates.py`)**

**`POST /persons/duplicate-check` body `{full\_name, phones\[], upazila\_id?, para\_village?, birth\_year?}` → list of candidates (max 5) with `score` \& `reasons`:**

**- Any normalized phone equal → score \*\*1.0\*\*, reason `phone`.**

**- Else `score = 0.6·name\_sim + 0.2·\[same upazila] + 0.15·\[same para\_village folded] + 0.05·\[|birth\_year diff| ≤ 3]`, where `name\_sim = pg\_trgm similarity(fold(name), persons.search\_text-name)`; candidates with `name\_sim ≥ 0.5`; return those with `score ≥ 0.55`.**

**The check is \*\*advisory\*\* (warn, don't block). Frontend calls it debounced (400 ms) while typing name/phone.**



**### 8.3 Relationships**

**- API accepts `{person\_x\_id, person\_y\_id, type\_code\_x\_to\_y}` in any order. Service: if `x\_id > y\_id` swap and use `inverse\_code` so storage satisfies `a<b`. Validate: persons exist \& differ \& not deleted; `category` derived from catalog; `strength` 1..5.**

**- Responses for a person's relationships return, per item: `other\_person` (summary), `my\_role` (what \*this\* person is to the other), `their\_role`, `category`, `strength`, `status`, `custom\_label`, `note`, `id`. Frontend never needs to reason about canonical order.**

**- Writes append to `relationship\_history` (§5.2).**

**- \*\*Effective edge weight\*\* (graph): `w = strength/5 × status\_factor`, `status\_factor = {active:1.0, strained:0.5, ended:0}`. `ended` edges are excluded from graph algorithms (but still shown in lists/history).**

**- \*\*Sign:\*\* `+1` for non-conflict, `−1` for `conflict`.**



**### 8.4 Notes \& mentions**

**- \*\*Mention token format\*\* stored in `body`: `@\[Display Name](p:<person\_uuid>)`. The editor inserts it when the user types `@` and picks a person. Parser `utils/mentions.py`: `extract\_mentions(body) -> list\[uuid]`, `to\_plain(body)` (replaces tokens with `@Display Name`). Rebuild `note\_mentions` on each note write; ignore mentions of deleted/non-existent persons.**

**- Money notes: if `amount` is set, `money\_direction` is required; `category` auto-set to `money` if left `general`.**

**- `is\_resolved` true → set `resolved\_at=now()`; false → clear.**

**- Target exactly one of person/institution/group.**



**### 8.5 Ranking (feed and profile)**



**\*\*Profile page order\*\* (SQL `ORDER BY`):**

**1. `is\_pinned DESC`**

**2. unresolved Urgent/Important first: `CASE WHEN NOT is\_resolved AND priority='urgent' THEN 0 WHEN NOT is\_resolved AND priority='important' THEN 1 ELSE 2 END`**

**3. `created\_at DESC`, `id DESC`.**



**\*\*Time-Boosted Ranking (`rank\_ts`)\*\* — "virtual time" trick that is cursor-friendly and needs no periodic recompute:**

**```**

**boost\_hours = { normal: 0, important: 48, urgent: 120 }**

**rank\_ts = created\_at + boost\_hours\[priority] hours      if NOT is\_resolved**

**rank\_ts = created\_at                                    if is\_resolved**

**```**

**Thus an Urgent note appears as if it were 5 days newer; as newer notes arrive it naturally sinks; resolving drops its boost immediately. Recompute `rank\_ts` in the service whenever `priority`, `is\_resolved` or `created\_at` changes (also during sync push; ignore any client-provided `rank\_ts`).**



**\*\*Feed tabs\*\* (`GET /feed?tab=smart|important|latest`):**

**- `smart`: order `(rank\_ts DESC, id DESC)`.**

**- `important`: filter `NOT is\_resolved AND priority IN ('important','urgent')`, order `(rank\_ts DESC, id DESC)`.**

**- `latest`: order `(created\_at DESC, id DESC)`.**

**Filters: `person\_id`, `upazila\_id/district\_id/division\_id` (via target person/institution/group location), `category`. Cursor = base64url of `{"k": <sort value ISO>, "id": uuid}`; query uses keyset `(k, id) < (:k, :id)`. Each item includes target summary (person name + thumb), priority badge, category, snippet (first 280 chars of plain text), mentions summary.**



**### 8.6 Institutions**

**`person\_institutions` is many-to-many with attributes (designation, `is\_current`, years). Marking a link `is\_current=false` requires/auto-suggests `left\_year`. Institution profile page lists current and former people.**



**---**



**## 9. SEARCH (`services/search.py`, Phase 2 + 7)**



**### 9.1 Location-based search — `GET /search/location?q=...`**

**1. `k = search\_key(q)` and `kl = fold\_latin(q)`.**

**2. \*\*Resolve\*\* `q` to locations:**

&#x20;  **a. exact match on folded name/alias; b. prefix match; c. trigram similarity `≥ 0.35` against `locations.search\_text`.**

&#x20;  **Keep top 3 candidates; if the best similarity ≥ 0.5 and leads the second by ≥ 0.1, use only the best.**

**3. \*\*Collect\*\* entities where `<level>\_id = matched id` (persons, institutions, family\_groups). Because ids are denormalized (division/district/upazila all stored), a division match returns everything inside it.**

**4. Also match `para\_village` (folded) with `ILIKE '%k%'` OR `similarity ≥ 0.45` (for neighbourhood/village names not in the locations table).**

**5. Response: `{matched\_locations:\[...], persons:\[...], institutions:\[...], groups:\[...], counts:{...}}` each list limited (default 50) with `has\_more` + cursor.**

**Must tolerate: Bengali or English input, small spelling mistakes ("Cumila", "Chittagang", "বরিশাল/বরিসাল").**



**### 9.2 Global Omni search — `GET /search/omni?q=...`**

**Sources \& weights (all comparisons on folded text):**

**| Source | Matching | Weight per hit |**

**|---|---|---|**

**| person name / surname / nickname | exact token 10; substring 6; trigram sim ≥ 0.4 → 4 | |**

**| person phone | substring of digits | 8 |**

**| person occupation / address / para\_village | substring | 3 |**

**| location names (person's division/district/upazila) | resolved via §9.1 | 3 |**

**| institution name of person's links | substring | 2 |**

**| notes on that person | substring in `notes.search\_text` | 2 each (cap 10) |**

**| relationship notes/custom\_label of that person's edges | substring | 1.5 each (cap 6) |**

**| notes that @mention the person | substring | 1 each (cap 3) |**



**\*\*Algorithm:\*\* tokenize `q` on whitespace (drop tokens < 2 chars). For each token compute the set of matching `person\_id`s across sources (indexed `ILIKE '%tok%'` using trigram GIN, + similarity for names). \*\*AND\*\* across tokens (intersection); if intersection is empty, fall back to \*\*OR\*\* ranked by number of tokens matched. Then, for the top 50 persons by score, fetch details and build:**

**```json**

**{ "person": {summary}, "score": 23.5, "total\_matches": 7,**

&#x20; **"matched\_fields": \["name","note","relationship\_note"],**

&#x20; **"snippets": \[ {"source":"note","source\_id":"…","text":"…<mark>জমি</mark>…"} ]   // max 3**

**}**

**```**

**A person appears \*\*once\*\* regardless of how many notes match; `total\_matches` counts all matching items. Snippets: window of ±60 chars around first match in `normalize(to\_plain(body))`, highlighting positions found in `fold(...)` (same length → offsets valid). HTML-escape text before inserting `<mark>`.**

**Performance target: \*\*< 500 ms\*\* at 10k persons / 100k notes.**



**### 9.3 Persons list search (`GET /persons?q=`)**

**Simple name/phone/location prefix+trigram search for pickers/autocomplete (< 150 ms).**



**---**



**## 10. GRAPH ENGINE (`app/graph`)**



**### 10.1 `GraphStore`**

**- Singleton per process. Loads: `nodes\[id] = {gender, is\_self, birth\_year, upazila\_id, para\_fold, address\_fold, institutions\[]…}`, `adj\[id] = list\[Edge]` where `Edge{other, rel\_id, category, type\_from\_here, strength, status, sign, w}`; excludes soft-deleted and `ended` edges (ended retained in a separate `ended\_edges` list for history use).**

**- \*\*Version check:\*\* before serving graph requests, compare `max(sync\_seq)` over `(persons, relationships, person\_institutions, family\_groups, group\_members, notes)` with the cached version (query result cached ≤ 2 s). If changed, rebuild (target < 1.5 s for 10k nodes/50k edges). Memory budget < 120 MB (free hosts have \~512 MB) — use `\_\_slots\_\_`/tuples, no networkx here.**

**- Provide: `neighbors(id)`, `degree(id)`, `positive\_neighbors(id, min\_strength)`, `ego(id, depth, filters)`.**



**### 10.2 Algorithms (`algorithms.py`, pure functions)**

**- `bfs\_shortest(a, b, include\_conflict=False, max\_depth=6)` → fewest hops; ties broken by higher product of weights.**

**- `strongest\_path(a, b, include\_conflict=False, max\_hops=6)` → Dijkstra with edge cost `−ln(w)` over \*\*positive\*\* edges (maximizes product of `w`); returns path, `path\_strength = Πw` (0..1), per-hop details. Hops through `strained` edges flagged.**

**- `closeness\_from(src, max\_hops=4)` → dict `id → Π w` along strongest positive path (used by decision engine; cache per `(src, version)`).**

**- `weighted\_degree(id)` = Σ `strength` of active edges (conflict excluded).**

**- `influence(id)` = `weighted\_degree(id) + 0.5·Σ\_neighbors weighted\_degree(n)/max(1,deg(n))` (cheap PageRank-like); `influence\_norm` = value / (95th percentile over all nodes), clamped 0..1.**

**- `common\_neighbors`, `adamic\_adar(a,b)` = Σ over common positive neighbors `z` of `1/ln(max(deg(z),2))`.**

**- `communities()` → label-propagation/Louvain on positive weighted edges (lazy `networkx.algorithms.community.louvain\_communities(seed=42)`); cache per version.**

**- Everything must be deterministic (fixed seeds, sorted iteration) so tests are stable.**



**### 10.3 Graph API (`/graph/\*`)**

**- `GET /graph/ego/{person\_id}?depth=1\&categories=family,social\&min\_strength=1\&include\_ended=false` → `{nodes:\[{id,name,thumb,is\_self,degree,…}], edges:\[{id,source,target,category,type\_label,strength,status,custom\_label,sign}]}`. \*\*Hard cap 300 nodes\*\* per response (`truncated:true` flag, prioritized by strength).**

**- `GET /graph/expand/{person\_id}?exclude=<csv ids>` → 1st-layer neighbors of a clicked node not already shown.**

**- `GET /graph/path?from=\&to=\&mode=shortest|strongest\&include\_conflict=false`.**

**- `GET /graph/family/{group\_id}` → nested structure: group tree with member lists for the Family Sub-group View.**

**- `GET /graph/ripple-view?target=…` is served by decision endpoints (§13) and returns highlighting sets.**



**---**



**## 11. SUGGESTIONS \& LINK PREDICTION (Phase 10)**



**All results share this envelope:**

**```json**

**{ "key": "stable-hash", "kind": "profile\_person|group\_member|person\_group|family\_inference|secret\_link|…",**

&#x20; **"score": 7.25, "confidence": 0.59,**

&#x20; **"subject": {...}, "candidate": {...},**

&#x20; **"reasons": \[ {"code":"same\_upazila","label":"একই উপজেলা","weight":2.0,"evidence":{...}} ],**

&#x20; **"dismissible": true }**

**```**

**`confidence = score / (score + 5)` unless the rule gives its own (family inference).**



**### 11.1 Profile auto-suggestion — `GET /suggestions/person/{id}`**

**Candidate pool = persons within graph distance 2, same upazila, same institutions, same groups (union, cap 500). Exclude: self, directly connected, deleted, dismissed. Score = Σ of the \*\*highest applicable\*\* location feature + the rest:**



**| Feature code | Weight | Rule |**

**|---|---|---|**

**| same\_para\_village | 3.0 | folded equal \& non-empty (else next) |**

**| same\_upazila | 2.0 | (if not para match) |**

**| same\_district | 1.0 | (if not upazila match) |**

**| mutual\_aa | 2.5 × min(AA, 4) | Adamic-Adar over common neighbors (2nd-layer) |**

**| same\_institution\_current | 3.0 | both `is\_current` at same institution |**

**| institution\_overlap\_years | +1.0 | overlapping `\[joined,left]` ranges (left=∞ if current) ≥ 1 year |**

**| same\_designation\_same\_inst | +1.0 | |**

**| same\_designation\_any | 0.5 | folded designation equal |**

**| same\_family\_group\_tree | 3.0 | members of the same group tree |**

**| co\_mention | 0.75 per note, cap 2.25 | both appear in the same note (target + mention, or two mentions) |**

**Return top 20 with reasons. Threshold `score ≥ 2.0`.**



**### 11.2 Family-group suggestions**

**- \*\*Members for a group/sub-group:\*\* `GET /suggestions/group/{group\_id}`: for each effective member `m` and each \*family\* edge `m–x` where `x` is not already in the group tree: add edge points `{spouse:5, parent:5, child:5, sibling:3, grandparent:2, grandchild:2, in-law types:2, other family:1}`; sum per `x`; `+1` for each additional distinct member linked to `x`. If the group has `anchor\_person\_id`, double the points for edges touching the anchor. Return top 30. Candidates must satisfy the family-group validation rule (§12.1).**

**- \*\*Groups for a person:\*\* `GET /suggestions/person-groups/{person\_id}`: for each group (kind-compatible) where the person is not a member: score = Σ over members `m` with a direct edge to the person: family groups use family edges (same points table), friend/political groups use social/power/business edges (strength). Show top 5 groups, reasons list the linking members.**

**- Triggered "automatically": the UI calls these when (a) a sub-group is created, (b) a member is added, (c) a profile opens.**



**### 11.3 Logical family inference (`family\_inference.py`)**

**Rule engine over \*\*family\*\* edges (active \& strained, not ended). For each 2-edge path `A –t1→ B –t2→ C` (types expressed \*\*A→B\*\* and \*\*B→C\*\*, `A≠C`), if \*\*no family edge exists between A and C\*\*, infer type(A→C):**



**| t1 (A→B) | t2 (B→C) | inferred A→C | base conf | meaning |**

**|---|---|---|---|---|**

**| child | parent | sibling | 0.90 | A and C share parent B (\*\*missing sibling\*\*) |**

**| parent | parent | grandparent | 0.95 | |**

**| child | child | grandchild | 0.95 | |**

**| sibling | parent | uncle\_aunt | 0.90 | A is uncle/aunt of C (\*\*চাচা/মামা শনাক্তকরণ\*\*) |**

**| child | sibling | nephew\_niece | 0.90 | |**

**| sibling | sibling | sibling | 0.80 | |**

**| parent | sibling | parent | 0.60 | |**

**| sibling | child | child | 0.60 | |**

**| spouse | parent | parent | 0.70 | step/co-parent |**

**| parent | spouse | parent\_in\_law | 0.90 | |**

**| spouse | sibling | sibling\_in\_law | 0.85 | |**

**| sibling | spouse | sibling\_in\_law | 0.85 | |**

**| child | spouse | parent | 0.60 | |**

**| parent | child | spouse | 0.50 | co-parents (possible spouses) |**

**| child | uncle\_aunt | cousin | 0.90 | |**

**Premise factor: `1.0` per active edge, `0.8` per strained edge; `conf = base × Π premise factors`. Multiple derivations of the same inferred edge combine by noisy-OR: `1 − Π(1 − conf\_i)`. Suggest only `conf ≥ 0.5`. Evidence lists the premise edge ids.**

**\*\*Uncle/aunt label:\*\* side from the linking parent (`B`'s gender: male → paternal, female → maternal); person's own gender: paternal male → চাচা, paternal female → ফুফু, maternal male → মামা, maternal female → খালা (use English equivalents in `en`). Unknown gender → generic "uncle/aunt".**

**Scope: `GET /predictions/family?person\_id=` (for one person; compute within 3 hops) — never run globally on 10k nodes in a request.**



**### 11.4 Secret-connection prediction (non-adjacent pairs) — `GET /predictions/links?person\_id=`**

**For candidate `c` (non-adjacent to the subject, within 3 hops or sharing institution/address):**

**| Signal code | Points |**

**|---|---|**

**| adamic\_adar | 2.5 × min(AA, 4) (only positive edges; hubs down-weighted by AA itself) |**

**| co\_mention | 1.0 per note, cap 3 (note about one mentions the other, or both mentioned together) |**

**| institution\_time\_overlap | `min(overlap\_years, 10)/10 × 3` |**

**| age\_cohort | +1.0 if `|birth\_year diff| ≤ 3` \*\*and\*\* (same para\_village or same institution) |**

**| same\_household\_signal (shadow) | +2.5 if `address\_detail` folded equal \& non-empty (≥ 8 chars) → suggest `possible family/household` |**

**| group\_to\_group\_indirect | +1.0 if they are in two groups linked by a `group\_links` row |**

**Show if `score ≥ 3.0`; predicted category hint: household/family signal → `family`; institution overlap → `business/social`; else `social`.**



**### 11.5 Shortest/Strongest Path Finder**

**Implemented in §10; UI in Phase 9 with Spotlight Dimming.**



**### 11.6 Dismiss mechanism**

**`POST /suggestions/dismiss {kind, key, payload}` stores in `suggestion\_dismissals`; `DELETE /suggestions/dismiss/{id}` un-dismisses. Keys are deterministic: `f"{kind}:{min(uuidA,uuidB)}:{max(uuidA,uuidB)}\[:{type\_code}]"` (for group suggestions `group\_member:{group\_id}:{person\_id}`; for person→group `person\_group:{person\_id}:{group\_id}`). All suggestion endpoints filter dismissed keys \*\*server-side\*\*.**



**---**



**## 12. SIGNED GRAPH, BEHAVIOR \& DOSSIER (Phase 11)**



**### 12.1 Family-group validation (implemented in Phase 5; referenced here)**

**For `kind='family'`: adding person `p` to group `G` (any depth) is allowed only if:**

**- the tree already has members → `p` has \*\*≥ 1 active family-category relationship\*\* with \*\*a member of the same tree\*\*; else**

**- the tree is empty → `p` has ≥ 1 active family-category relationship with anyone (or `p.is\_self`).**

**Violation → `422 {code:"not\_family\_related"}` with message naming the rule. `political\_circle` and `friend\_gang` have \*\*no\*\* such restriction.**



**### 12.2 Signed-graph alerts — `GET /intel/alerts`**

**Edge sign: conflict = −1, others +1. Consider only active/strained edges with `strength ≥ 2` for alert generation.**

**1. \*\*Double agent / dual loyalty:\*\* person `X` with positive edges (strength ≥ 3) to both `A` and `B`, where `A–B` is a conflict edge. If `A` or `B` is the owner (or in owner's inner circle: `closeness ≥ 0.3`) → severity `high`, else `medium`. `severity\_score = min(w(X,A), w(X,B))`. These are also the \*\*Unstable Triangles\*\* (two positive edges + one negative).**

**2. \*\*Opponent-circle risk:\*\* for each opponent `O` with a conflict edge to the owner: list `O`'s positive neighbors (strength ≥ 3) that also appear in the owner's circle (`closeness ≥ 0.2`); `risk = Σ closeness(P)·w(P,O)`.**

**3. \*\*Auto-cluster suggestions:\*\* from `communities()`: clusters with ≥ 3 members where \*\*no\*\* single family\_group/friend\_gang contains ≥ 70% of them → suggest creating a group (with the member list).**

**4. \*\*Duplicate profile merge candidates\*\* `GET /intel/duplicates`: pairs with equal phone, or `name\_sim ≥ 0.8` and (same upazila or same para\_village). Merge = `POST /persons/{primary}/merge {secondary\_id}`: re-point relationships (if both have the same `(pair,type)` keep the higher strength \& concatenate notes), notes, mentions (rewrite tokens), group memberships (respect unique rule), institution links; union phones; keep non-empty fields of primary else secondary; set `secondary.merged\_into\_id`, soft-delete it; all inside one transaction; record history.**



**### 12.3 Behavioral metrics — `GET /intel/person/{id}/metrics`**

**All metrics return `{value, n, confidence: low|medium|high, explanation, evidence}` where confidence is `low` if sample `n < 3`. \*\*Never present as fact.\*\***



**- \*\*Reliability (0–100):\*\* over the person's notes with `category IN (followup, money)` and a `due\_date`: `kept` = resolved with `resolved\_at ≤ due\_date end` (or resolved and no due date); `broken` = unresolved and `due\_date < today` \*\*or\*\* resolved after due date. `reliability = 100 × (kept + 1) / (kept + broken + 2)` (Laplace). `n = kept + broken`.**

**- \*\*Loyalty Volatility (0–100):\*\* from `relationship\_history` (last 365 d) of edges touching the person; weighted events `w`: →strained +1, →ended +1.5, strength change ≥ 2 +1, new conflict edge +2, positive→conflict flip on same pair +3. `volatility = 100 × (1 − exp(−w/6))`.**

**- \*\*Conflict Proneness (0–100):\*\* `100 × min(1, 0.6 × conflict\_edges/max(3, total\_edges) + 0.4 × neg\_notes\_180d/max(5, notes\_180d))`.**

**- \*\*Unstable triangles:\*\* count from §12.2.1 containing the person.**

**- \*\*Defection signal (দলবদল):\*\* within the person's community/group `C`: `score = 2 × (#edges to members of C whose strength dropped in last 90 d) + 3 × (#new positive edges in last 90 d to persons in conflict with ≥ 1 member of C) + 1 × (#negative-sentiment notes in 90 d mentioning members of C)`. Flag when `score ≥ 5`.**

**- \*\*Influence Velocity:\*\* `I\_now` vs `I\_90` (influence per §10.2 using edges that existed 90 days ago, reconstructed from `created\_at`, `deleted\_at` and `relationship\_history`), plus `0.5 × mentions\_90d`. `velocity = (I\_now − I\_90) / max(I\_90, 1)`; label `rising (> +0.15)`, `falling (< −0.15)`, else `stable`.**

**- \*\*Stress cluster:\*\* connected components over edges that are `strained` or `conflict`, size ≥ 3; `severity = #urgent unresolved + #negative notes (60 d)` inside the component. `GET /intel/stress-clusters`.**



**### 12.4 Time-pattern analysis — `GET /intel/time-patterns`**

**- Per person: histogram of notes by month and weekday → "peak month", "peak weekday" (needs ≥ 8 notes).**

**- \*\*Synchronous activity:\*\* bucket notes by calendar day per person (note target and mentioned persons count as active that day). For persons with ≥ 4 active days: `jaccard(days\_a, days\_b) ≥ 0.5` and `shared ≥ 3` → report pair with score `jaccard × min(shared,10)/10`.**



**### 12.5 Evidence-backed Dossier (rule-based, \*\*no LLM\*\*) — `GET /intel/dossier/{person\_id}`; `POST …/regenerate`**

**Interface:**

**```python**

**class DossierGenerator(Protocol):**

&#x20;   **version: int**

&#x20;   **def generate(self, person\_id: UUID, ctx: DossierContext) -> Dossier: ...**

**```**

**Default implementation `RuleBasedDossier` produces sections, each statement carrying evidence:**

**1. \*\*Overview\*\* (name, location, occupation, institutions, degree, top 5 connections by strength).**

**2. \*\*Relationships\*\* (counts per category, strained/ended list with `relationship` ids, conflicts).**

**3. \*\*Behavior\*\* (metrics from §12.3, shown only when `n ≥ 3`, with plain-language sentences from templates).**

**4. \*\*Notes highlights:\*\* latest urgent/important unresolved notes; money notes summary; negative-sentiment notes — each statement lists `evidence: \[{note\_id, snippet}]`.**

**5. \*\*Alerts\*\* involving the person (double agent, unstable triangles, defection signal, stress cluster).**

**6. \*\*Open follow-ups\*\* (due soon/overdue).**

**Cache in `dossier\_cache` keyed by `input\_hash = sha1(max sync\_seq among the person's notes, edges (incl. neighbors' edge count), institution links) + algo\_version`. Regenerate only if hash changed or forced.**

**Bilingual template strings in `i18n` (bn/en). Statements without evidence are \*\*not allowed\*\*.**



**---**



**## 13. DECISION ENGINE (Phase 12)**



**All decision endpoints are \*\*simulators\*\* relative to the \*\*Ego node\*\* (`is\_self`). Outputs always contain: numeric sub-scores, ranked lists with `reasons`, a plain-language summary, and the disclaimer flag `"is\_estimate": true`.**



**Definitions (using §10.2): `closeness(P)` = strongest positive path product from owner to `P` (≤ 4 hops); `Tie(T,P)` = strongest positive path product from `T` to `P` (≤ 2 hops; hop-2 multiplied by 0.5); `influence\_norm(P)`; `reliability(P)/100` from §12.3 (default 0.5 if `n<3`). "Owner circle" = `{P : closeness(P) ≥ 0.2}`.**



**### 13.1 Conflict Ripple — `POST /decision/conflict {target\_id}`**

**1. \*\*Crossfire list:\*\* for every `P` with `Tie(T,P) > 0`, `P ≠ owner, T`: `crossfire(P) = closeness(P) × Tie(T,P)`; keep `> 0.05`. Classify each as `family / friend / business\_partner / other` using the owner↔P direct edge category if one exists, else the first-hop category on the owner's path. Return top 30.**

**2. \*\*Institutional exposure:\*\* institutions where `T` is currently linked; `exposure\_score = 100 × (1 − exp(−Σ closeness(Q)/2))` summed over owner-circle persons `Q` currently linked to those institutions, \*\*plus\*\* 1.0 per institution where the owner himself is currently linked. List institutions and the owner-circle people inside.**

**3. \*\*Retaliation risk (পাল্টা ক্ষতির ঝুঁকি):\*\* `risk = 100 × clamp(0.5 × influence\_norm(T) + 0.3 × min(1, allies(T)/10) + 0.2 × leverage(T), 0, 1)` where `allies(T)` = # of T's active positive edges with strength ≥ 3 to owner-circle-adjacent persons or institutions heads, and `leverage(T)` = `min(1, outstanding payable to T / 100000)` + `0.3` if T holds a `leader/patron/boss` power edge over an owner-circle person (clamped to 1). Label: low `< 33`, medium `< 66`, else high.**

**4. \*\*Silver lining:\*\* T's existing conflict opponents who are positive to the owner (enemy-of-enemy), listed as potential allies.**

**5. Output `highlight\_node\_ids` for Spotlight Dimming.**



**### 13.2 Alliance \& Deal Ripple — `POST /decision/alliance {target\_id}`**

**- \*\*Gains (access/profit):\*\* for persons `P` with `Tie(T,P) > 0` and `closeness(P) < 0.1` (currently outside owner's reach): `gain(P) = Tie(T,P) × (0.5 + 0.5 × influence\_norm(P)) × (1.2 if P has business/power edge to T else 1.0)`. Return top 20 with total `gain\_sum`.**

**- \*\*Hidden losses:\*\* (a) owner-circle `Q` with a conflict edge to `T`: `loss = closeness(Q) × strength/5`; (b) `Q` with a conflict edge to someone in T's inner circle (`Tie ≥ 0.5`): `0.5 ×` same formula. Return list with `loss\_sum`.**

**- Present \*\*both\*\* sums plus top items; a derived `net = gain\_sum\_normalized − loss\_sum\_normalized` (each normalized by their 95th-percentile reference constants) is shown labelled "indicative only".**



**### 13.3 Financial Risk Radar — `GET /decision/financial-radar`**

**Data: unresolved money notes (`amount`, `money\_direction`) grouped by target person; `creditor↔debtor` business edges.**

**- Totals: `receivable\_total`, `payable\_total`, `overdue\_receivable` (due\_date < today).**

**- Per debtor `X` (someone who owes the owner): `p\_default(X) = clamp(0.5 × (1 − reliability(X)/100) + 0.3 × overdue\_ratio(X) + 0.2 × min(1, debts\_owed\_by(X)/3), 0, 1)` where `overdue\_ratio` = overdue amount ÷ total amount owed by X, `debts\_owed\_by(X)` = number of `debtor` edges where X is the debtor.**

**- \*\*Chain default risk:\*\* `p\_chain(X) = 1 − (1 − p\_default(X)) × Π\_{Y ∈ debtors\_of(X)} (1 − 0.5 × p\_default(Y))` where `debtors\_of(X)` = persons who are X's debtors by edge (X is their creditor) and for whom the owner has no direct note (their failure to pay X reduces X's capacity to pay the owner).**

**- `expected\_loss(X) = amount\_owed(X) × p\_chain(X)`; return sorted list + `total\_expected\_loss`.**

**- Also list payables due soon.**



**### 13.4 Leverage \& Mediator Finder — `POST /decision/mediators`**

**Body: `{mode: "request"|"mediate", target\_id, other\_id?}`.**

**- `request` (get work done from `T`): for each candidate `M` (not owner/T; exclude `M` with conflict edge to owner or `T`): `score(M) = closeness(M) × Tie(M,T) × (0.5 + 0.5 × influence\_norm(M)) × (0.5 + 0.5 × reliability(M)/100)`.**

**- `mediate` (resolve conflict between `T` and `other`): `score(M) = min(Tie(M,T), Tie(M,other)) × (0.5 + 0.5 × influence\_norm(M)) × (0.5 + 0.5 × reliability(M)/100)`; exclude `M` with a conflict edge to either.**

**Return top 10 with reasons (`path`, scores) and the recommended order of approach.**



**---**



**## 14. SYNC \& BACKUP**



**### 14.1 Sync protocol (server endpoints built in Phase 13; mobile client in Phase 14)**

**- \*\*Pull:\*\* `GET /sync/pull?since=<sync\_seq>\&limit=500` → `{changes:\[{entity,id,data}], next\_since, has\_more}`. Includes soft-deleted rows (tombstones, `deleted\_at` set). First sync uses `since=0`. Reference tables (`locations`, `relation\_types`) are fetched via their own endpoints with `ETag`.**

**- \*\*Push:\*\* `POST /sync/push {device\_id, changes:\[{entity,id,op:"upsert"|"delete",updated\_at,data}]}` processed \*\*in entity dependency order\*\* (`persons, institutions, family\_groups, relationships, person\_institutions, group\_members, group\_links, notes, suggestion\_dismissals`). For each change: \*\*Last-Write-Wins\*\* — apply only if `incoming.updated\_at > row.updated\_at` (equal → server wins). Returns per-change `{id, status: "applied"|"stale"|"rejected", reason?}`. A missing parent FK → `rejected` with `reason:"missing\_parent"` (client retries after next pull). Business rules (unique, family-group validation, canonical relationship ordering) are \*\*re-validated server-side\*\*; server recomputes derived fields (`rank\_ts`, `search\_text`, `note\_mentions`, `relationship\_history`).**

**- Images are uploaded through the normal media endpoint (queued by the client separately).**

**- A sync test harness with two simulated clients is part of Phase 13 DoD.**



**### 14.2 Encrypted backup / restore (works from web Settings page)**

**- `POST /backup/export {password}` → streams a file `personal-graph-YYYYMMDD-HHMM.pgb`.**

&#x20; **- Format: header `magic "PGB1"` (4 B) + `version u8` + `salt (16 B)` + `kdf params` + sequence of \*\*AES-256-GCM chunks\*\* (64 KB plaintext each, nonce = 96-bit counter-derived, per-chunk tag). Plaintext = gzip'd \*\*JSON Lines\*\*, one object per row: `{"t": "<table>", "r": {...}}`, all synced tables \*\*including soft-deleted rows\*\*, plus `locations`/`relation\_types` version marker, `notes`' derived fields excluded (rebuilt on restore).**

&#x20; **- KDF: \*\*Argon2id\*\* (time=3, memory=64 MB, parallelism=1) → 32-byte key. Password min 12 chars. \*\*Stream\*\* the output (do not build the whole file in RAM; free hosts have \~512 MB).**

&#x20; **- Photos are \*\*not\*\* inside the file (kept in R2); manifest of `photo\_key`s is. (Optional later: separate photo archive.)**

**- `POST /backup/restore` (multipart: file + password + `mode=replace|merge`) → verifies header \& tags (wrong password/corruption → 400 `bad\_backup`), then \*\*in one transaction\*\*: `replace` truncates synced tables then loads; `merge` upserts by LWW rules. Rebuild derived data (`note\_mentions`, `rank\_ts`, `search\_text`, `search\_ngrams` if used), reset `sync\_seq`s through the trigger. Requires a fresh confirmation of the owner's password in the request.**

**- Round-trip test: export → wipe → restore → row-level equality.**



**---**



**## 15. API REFERENCE (`/api/v1`)**



**> Implement exactly these routes (names may be extended only if needed; log in DECISIONS.md). `{id}` = UUID.**



**\*\*Auth:\*\* `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`, `POST /auth/change-password`, `POST /auth/2fa/setup`, `POST /auth/2fa/enable`, `POST /auth/2fa/disable`.**



**\*\*Reference:\*\* `GET /locations` (full tree, `ETag`), `GET /relation-types`.**



**\*\*Persons:\*\* `GET /persons` (q, division\_id, district\_id, upazila\_id, para\_village, has\_phone, cursor, limit), `POST /persons`, `GET /persons/{id}`, `PATCH /persons/{id}`, `DELETE /persons/{id}`, `POST /persons/{id}/restore`, `POST /persons/{id}/set-self`, `POST /persons/{id}/photo`, `DELETE /persons/{id}/photo`, `POST /persons/duplicate-check`, `POST /persons/bulk-import/preview`, `POST /persons/bulk-import/commit`, `POST /persons/quick-add` (create person + optional relationship to a context person/group in one call), `POST /persons/{id}/merge`, `GET /persons/{id}/relationships`, `GET /persons/{id}/notes`, `GET /persons/{id}/institutions`, `GET /persons/{id}/groups`.**



**\*\*Relationships:\*\* `POST /relationships`, `GET /relationships/{id}`, `PATCH /relationships/{id}`, `DELETE /relationships/{id}`, `GET /relationships/{id}/history`.**



**\*\*Institutions:\*\* `GET/POST /institutions`, `GET/PATCH/DELETE /institutions/{id}`, `GET /institutions/{id}/people`, `POST /person-institutions`, `PATCH/DELETE /person-institutions/{id}`.**



**\*\*Groups:\*\* `GET/POST /groups` (filter `kind`, `parent\_id`, location), `GET/PATCH/DELETE /groups/{id}`, `GET /groups/{id}/tree`, `GET /groups/{id}/members` (`effective=true|false`), `POST /groups/{id}/members`, `DELETE /groups/{id}/members/{person\_id}`, `POST /groups/{id}/members/{person\_id}/move {to\_group\_id}`, `GET/POST /group-links`, `PATCH/DELETE /group-links/{id}`.**



**\*\*Notes \& Feed:\*\* `POST /notes`, `GET /notes/{id}`, `PATCH /notes/{id}`, `DELETE /notes/{id}`, `POST /notes/{id}/resolve`, `POST /notes/{id}/pin`, `GET /feed`.**



**\*\*Search:\*\* `GET /search/location`, `GET /search/omni`.**



**\*\*Suggestions \& Predictions:\*\* `GET /suggestions/person/{id}`, `GET /suggestions/group/{id}`, `GET /suggestions/person-groups/{id}`, `GET /predictions/family`, `GET /predictions/links`, `POST /suggestions/dismiss`, `DELETE /suggestions/dismiss/{id}`.**



**\*\*Graph:\*\* `GET /graph/ego/{id}`, `GET /graph/expand/{id}`, `GET /graph/path`, `GET /graph/family/{group\_id}`.**



**\*\*Intel:\*\* `GET /intel/alerts`, `GET /intel/person/{id}/metrics`, `GET /intel/dossier/{id}`, `POST /intel/dossier/{id}/regenerate`, `GET /intel/time-patterns`, `GET /intel/stress-clusters`, `GET /intel/clusters`, `GET /intel/duplicates`.**



**\*\*Decision:\*\* `POST /decision/conflict`, `POST /decision/alliance`, `GET /decision/financial-radar`, `POST /decision/mediators`.**



**\*\*Sync / Backup:\*\* `GET /sync/pull`, `POST /sync/push`, `POST /backup/export`, `POST /backup/restore`.**



**\*\*Ops:\*\* `GET /health` (no auth; returns `{status, db, version}`).**



**\*\*Bulk import:\*\* CSV/XLSX-free: accept \*\*CSV (UTF-8)\*\* with header `full\_name,surname,phone,occupation,birth\_year,division,district,upazila,para\_village,address\_detail,gender`. `preview` returns row-wise validation + duplicate flags (using §8.2) + location name resolution (§9.1 logic) with no writes; `commit` writes valid rows chosen by the user (skip/merge/create) in one transaction; max 2,000 rows per request.**



**---**



**## 16. FRONTEND SPEC (Web)**



**### 16.1 General**

**- Bengali-first UI with English toggle (`react-i18next`; all strings in `i18n/bn.json`, `en.json`). Fonts: \*\*Noto Sans Bengali\*\* (fallback Hind Siliguri). Test that conjuncts/vowel signs render correctly.**

**- State: TanStack Query for server data; Zustand for UI state (selected person, graph mode, filters). Access token in memory; refresh token in `httpOnly`-style approach is impossible on a static host → store refresh token in `localStorage` \*\*with rotation\*\* and short access TTL; auto-refresh on 401 once.**

**- Responsive (desktop-first, usable on phone browser). Dark/light theme.**

**- Virtualized long lists (`@tanstack/react-virtual`) for people list and feed.**

**- Global \*\*Omni search bar\*\* in the top nav (shortcut `/` or `Ctrl+K`), debounced 300 ms.**



**### 16.2 Pages / features**

**1. \*\*Login\*\* (+ TOTP field when required).**

**2. \*\*Home = `/status` Feed:\*\* quick-post composer on top (person picker with autocomplete → note textarea with `@mention` picker → priority/category/due/amount chips → post); location filter; tabs \*\*Smart / Important / Latest\*\*; infinite scroll (cursor). Each card: person avatar+name, priority badge, category chip, snippet, pin/resolve actions, link to profile.**

**3. \*\*People list:\*\* search, location filter, sort; "New person" form with \*\*live duplicate warning\*\* banner; \*\*Bulk import\*\* wizard (upload → preview table → commit).**

**4. \*\*Person profile:\*\* header (photo, name, phones, occupation, location); tabs: \*\*Notes\*\* (sorted per §8.5; add note), \*\*Relations\*\* (grouped by 5 categories, strength dots, status chip, custom label; add/edit relationship dialog with type pickers), \*\*Institutions\*\*, \*\*Groups\*\*, \*\*Suggestions\*\* (profile + group + family-inference + secret links, each with reasons \& \*\*Dismiss\*\*), \*\*Insights\*\* (metrics, alerts, dossier with evidence links to notes), \*\*Graph\*\* (mini ego graph + "open in full graph").**

**5. \*\*Institutions:\*\* list/profile, people (current/former).**

**6. \*\*Family Groups:\*\* list; group page with sub-group tree, members, move-member dialog, group links, "Add suggested members" panel.**

**7. \*\*Search results page:\*\* Location results (tabs: persons/institutions/groups) and Omni results (grouped per person, highlighted snippets, "N matches").**

**8. \*\*Graph page\*\* (see 16.3).**

**9. \*\*Decision Lab:\*\* choose target → tabs \*Conflict Ripple / Alliance / Financial Radar / Mediator\*; results with lists + bar summaries; button "Show on graph" (Spotlight mode).**

**10. \*\*Alerts:\*\* signed-graph alerts, duplicates, clusters, stress clusters.**

**11. \*\*Settings:\*\* profile of owner (Ego), language/theme, change password, 2FA, \*\*Backup (download) \& Restore (upload)\*\* with password dialogs, "About/health".**



**### 16.3 Graph visualization (React Flow)**

**- \*\*Progressive Ego Graph:\*\* show selected person at center + depth-1 neighbors; \*\*click\*\* selects \& opens Inspector Drawer; \*\*double-click\*\* expands that node's neighbors via `/graph/expand` (animated, no full re-layout of existing nodes). Never render > \~300 nodes.**

**- \*\*Layout:\*\* deterministic radial: center node; depth-1 on ring radius 220 grouped by category sectors; depth-2 on ring 420 near their parent's angle; collision nudging. (Use simple custom code or `d3-force` with fixed seed for expanded nodes only.)**

**- \*\*Visual language:\*\***

&#x20; **| Category | Color | Style |**

&#x20; **|---|---|---|**

&#x20; **| family | green `#22c55e` | solid |**

&#x20; **| social | blue `#3b82f6` | solid |**

&#x20; **| power | amber `#f59e0b` / purple `#8b5cf6` | solid, \*\*arrowhead\*\* from stronger role (leader/patron/boss) |**

&#x20; **| business | teal/slate `#0f766e` | solid |**

&#x20; **| conflict | red `#ef4444` | \*\*animated dashed\*\* |**

&#x20; **Edge width = `1 + strength × 0.8` px. Edge label = `custom\_label` (else type label). `strained` edges rendered with reduced opacity + small ⚠; `ended` hidden unless "show ended" toggle. Node: circular avatar (thumb) + name; Ego node ringed/gold.**

**- \*\*Inspector Drawer (right side):\*\* for node → profile summary, top notes, quick actions; for edge → both roles, strength, status, custom label, full note, history link.**

**- \*\*4 dedicated modes (tabs on graph page):\*\***

&#x20; **1. \*\*Ego Radial View\*\* (above).**

&#x20; **2. \*\*Family Sub-group View:\*\* React Flow \*\*group nodes\*\* (nested boxes via `parentId` + `extent:'parent'`): e.g., "ঢাকার নবাব" box containing sub-group boxes ("ভাইদের পরিবার") containing member nodes; group-link edges drawn between boxes with link-type label.**

&#x20; **3. \*\*Spotlight Dimming Mode:\*\* used for Conflict Ripple \& Shortest/Strongest Path: non-involved nodes/edges at 15% opacity; involved set highlighted; path hops numbered; side panel lists the ranked results.**

&#x20; **4. \*\*Category / Strength layer filter:\*\* checkboxes per category + min-strength slider + status toggles; applies to any mode and re-queries/filters client-side.**

**- Performance: memoize node/edge components; `onlyRenderVisibleElements`; avoid re-creating `nodeTypes`.**



**### 16.4 Frontend quality bar**

**- TypeScript `strict`; API types generated from backend OpenAPI (`openapi-typescript`) — \*\*do not hand-write duplicate types\*\*.**

**- Loading/empty/error states for every query. Optimistic updates for pin/resolve.**

**- Accessibility basics (labels, focus, contrast); keyboard-operable dialogs.**



**---**



**## 17. SECURITY, PERFORMANCE \& FREE-TIER OPERATIONS**



**### 17.1 Security checklist**

**- HTTPS only (hosts provide TLS). CORS: allow \*\*only\*\* the web origin (env `CORS\_ORIGINS`).**

**- Security headers on API (`X-Content-Type-Options`, `Referrer-Policy`, HSTS) and Pages `\_headers` file (CSP: self + API origin + R2 image origin).**

**- Argon2id; JWT secret ≥ 32 bytes from env; access TTL 15 min; refresh rotation + reuse detection; lockout; optional TOTP.**

**- Pydantic validation everywhere; \*\*no raw SQL string interpolation\*\* (always bound params).**

**- Upload validation (type sniffing with Pillow, size limits, EXIF stripped).**

**- Logs must \*\*not\*\* contain note bodies, phone numbers or tokens. Use request-id logging.**

**- Backup password min 12 chars; Argon2id KDF; AES-256-GCM; constant-time compare.**

**- `DEBUG=false` default; OpenAPI docs disabled in prod unless `ENABLE\_DOCS=true`.**

**- Rationale for \*\*no E2EE:\*\* server-side search, trigram indexes and graph analytics need plaintext; mitigated by the controls above and encrypted off-site backups.**



**### 17.2 Performance targets (at 10k persons / \~50k edges / 100k notes; warm server)**

**| Operation | Target p95 |**

**|---|---|**

**| Person list page / autocomplete | < 200 ms |**

**| Profile (person + first page of notes + relations) | < 300 ms |**

**| Feed page (50 items) | < 250 ms |**

**| Omni search | < 500 ms |**

**| Ego graph depth 2 | < 400 ms |**

**| Path finder | < 300 ms |**

**| Profile suggestions | < 800 ms |**

**| Dossier (cached / cold) | < 100 ms / < 2 s |**

**`scripts/seed\_demo.py` generates a realistic 10k/50k/100k dataset (synthetic Bengali \& English names, clustered families, institutions); `scripts/bench.py` measures the table above. Fix with indexes/`EXPLAIN ANALYZE` — record results in `docs/PROGRESS.md`.**



**### 17.3 Free-tier operations**

**- \*\*Neon (0.5 GB):\*\* estimate ≈ persons 15 MB + relationships 10 MB + notes \~100 MB incl. indexes → fits. Use the \*\*pooled\*\* connection string; `pool\_pre\_ping=True`, small pool (5); expect a first-query delay after auto-suspend.**

**- \*\*Backend host (Render/Koyeb/Fly free):\*\* single worker (`uvicorn --workers 1`) so the in-memory GraphStore is consistent; cold starts accepted. Optional keep-alive: a GitHub Actions cron pinging `/health` every 10 minutes (best effort).**

**- \*\*R2 (10 GB free):\*\* photos only; ≈ 60–100 KB each.**

**- \*\*Cloudflare Pages:\*\* static web build.**

**- \*\*Env vars (backend `.env.example`):\*\* `DATABASE\_URL, JWT\_SECRET, CORS\_ORIGINS, R2\_ACCOUNT\_ID, R2\_ACCESS\_KEY\_ID, R2\_SECRET\_ACCESS\_KEY, R2\_BUCKET, ENABLE\_DOCS, ENV`. \*\*Web:\*\* `VITE\_API\_BASE\_URL`.**



**---**



**## 18. PHASES (EXECUTION PLAN)**



**> Format: tasks `T<phase>.<n>`; each ends with tests/commit. \*\*DoD\*\* = must all be true before moving on.**



**### PHASE 0 — Repo, tooling \& spikes**

**- \[ ] T0.1 Create the monorepo structure (§4) with empty packages, `README.md`, `.gitignore`, `docs/PROGRESS.md`, `docs/DECISIONS.md`.**

**- \[ ] T0.2 `docker-compose.yml` with Postgres 15 (`POSTGRES\_DB=pg`, volume) and enable `pg\_trgm`.**

**- \[ ] T0.3 Backend scaffold: `pyproject.toml` (deps: fastapi, uvicorn, sqlalchemy, psycopg\[binary], alembic, pydantic-settings, argon2-cffi, pyjwt, pyotp, slowapi, boto3, pillow, cryptography, pytest, pytest-cov, httpx, ruff), `app/main.py` with `/health`.**

**- \[ ] T0.4 Web scaffold: Vite React TS strict + Tailwind + React Router + TanStack Query + i18n; a blank page that calls `/health`.**

**- \[ ] T0.5 CI workflow: ruff + pytest (Postgres service) + web typecheck/lint/vitest.**

**- \[ ] T0.6 \*\*Spike:\*\* verify Bengali trigram behavior (§7.4) locally and (if the owner has a Neon DB) on Neon; document result \& chosen fallback in DECISIONS.md.**

**\*\*DoD:\*\* `docker compose up -d`, backend `/health` OK, web renders and shows API status, CI green, spike documented.**



**### PHASE 1 — Backend foundation**

**- \[ ] T1.1 `core/config.py` (pydantic-settings), `core/db.py` (engine, session dep), `core/errors.py` (error shape + handlers), `core/pagination.py` (cursor helpers), `core/constants.py` (empty sections with headings for later weights).**

**- \[ ] T1.2 `models/mixins.py` (SyncMixin) + Alembic baseline migration incl. `sync\_seq\_global` and trigger helper function.**

**- \[ ] T1.3 Models + migration for `users`, `refresh\_tokens`, `locations`, `relation\_types`.**

**- \[ ] T1.4 `utils/uuid7.py` and `utils/mentions.py` skeletons with tests.**

**- \[ ] T1.5 Auth: `core/security.py` (argon2, JWT, refresh rotation, lockout), routers `/auth/\*`, TOTP setup/enable/disable, slowapi limits.**

**- \[ ] T1.6 CLI: `create-owner` (single user guard), `seed` (stub), `reset-lockout`.**

**- \[ ] T1.7 Tests: login success/failure, lockout, refresh rotation \& reuse detection, `/auth/me`, protected route 401, second owner creation refused.**

**\*\*DoD:\*\* migrations apply on empty DB; owner can log in via API; all auth tests pass; coverage on `core/security.py` ≥ 85%.**



**### PHASE 2 — Locations \& Bengali text**

**- \[ ] T2.1 `utils/bn\_text.py`: `normalize`, `fold`, `fold\_latin`, `search\_key`, `strip\_zw`, digit conversion. \*\*Tests (≥ 30 cases)\*\*: NFC of `ড়/ঢ়/য়`, ZWJ removal, folding pairs (`শহর/সহর/ষহর`, `ঈশ্বর/ইশ্বর`), length-preservation property test for `fold`, Latin loose keys (`Barishal=Barisal`, `Cumilla=Comilla`).**

**- \[ ] T2.2 `utils/phone.py` + tests (all formats in §7.3).**

**- \[ ] T2.3 Build `bd\_locations.json` (§6.2) + `relation\_types.json` (§6.1); `seed` command loads both idempotently; counts logged.**

**- \[ ] T2.4 `GET /locations` (tree, ETag), `GET /relation-types`.**

**- \[ ] T2.5 Location resolver service (§9.1 steps 1–2) + endpoint `GET /search/location` returning `matched\_locations` only for now (entity lists come in later phases).**

**- \[ ] T2.6 Tests: Bengali \& English queries, misspellings ("Chittagang", "Cumila", "বরিসাল"), division query includes all child ids.**

**\*\*DoD:\*\* seeded DB has 8/64/≈495 locations; resolver passes spelling-tolerance tests; text utils fully tested.**



**### PHASE 3 — Persons**

**- \[ ] T3.1 Models + migration: `persons` (with indexes, unique `is\_self`).**

**- \[ ] T3.2 Schemas, service \& router: create/read/update/soft-delete/restore (with cascades), location consistency rules, phone normalization, `search\_text` maintenance.**

**- \[ ] T3.3 Ego node: `create-owner` also creates `is\_self` person; `set-self`; guards (cannot delete/merge self).**

**- \[ ] T3.4 `GET /persons` with cursor, filters, `q` (name/phone/location) — verify with `EXPLAIN` that GIN indexes are used.**

**- \[ ] T3.5 Duplicate check (§8.2) endpoint + tests.**

**- \[ ] T3.6 Photo upload/delete (R2 via boto3; \*\*abstract storage behind `StorageBackend` interface with a local-disk implementation for dev/tests\*\*); presigned URL helper; tests with local backend.**

**- \[ ] T3.7 Bulk import preview/commit (§15) + tests (valid/invalid rows, duplicate flags, location name resolution).**

**- \[ ] T3.8 `quick-add` endpoint (person + optional relationship stub is wired in Phase 4; for now person + optional institution link or group placeholder returns 501 for unsupported parts — document).**

**\*\*DoD:\*\* all person endpoints and tests pass; `seed\_demo.py` can create 10k persons in < 60 s; list/autocomplete meets § 17.2 targets locally.**



**### PHASE 4 — Relationships \& Institutions**

**- \[ ] T4.1 Models + migrations: `relationships`, `relationship\_history`, `institutions`, `person\_institutions`.**

**- \[ ] T4.2 Relationship service: canonical ordering + inverse type, category validation, unique rule, history logging; router \& schemas with perspective fields (`my\_role`, `their\_role`).**

**- \[ ] T4.3 `GET /persons/{id}/relationships` grouped/sortable; `PATCH` with history on status/strength; soft delete.**

**- \[ ] T4.4 Institutions CRUD + `person\_institutions` CRUD (+ `is\_current`/years rules) + `GET /institutions/{id}/people`.**

**- \[ ] T4.5 Wire `quick-add` to create a relationship in the same transaction.**

**- \[ ] T4.6 Extend `GET /search/location` to also return institutions \& persons (+ `para\_village` matching) with counts (complete §9.1).**

**- \[ ] T4.7 Tests: swap/inverse correctness for \*\*every\*\* type in the catalog (parametrized), multi-category on same pair, uniqueness, history rows, perspective output from both sides, person delete cascades.**

**\*\*DoD:\*\* creating a relationship from either side yields identical stored row and correct roles from both perspectives; history verified; location search returns persons/institutions.**



**### PHASE 5 — Family groups**

**- \[ ] T5.1 Models + migrations: `family\_groups`, `group\_members`, `group\_links` (unique partial indexes).**

**- \[ ] T5.2 Group service: create (kind, location), sub-group creation (parent, inherit kind, depth ≤ 3, set `root\_group\_id`), tree retrieval, effective members.**

**- \[ ] T5.3 Membership: add with \*\*family validation (§12.1)\*\*, unique-per-tree rule, remove, \*\*move\*\* (atomic: soft-delete old membership + create new, no duplicates).**

**- \[ ] T5.4 Group links CRUD (+ validation, label mapping).**

**- \[ ] T5.5 Political circle \& friend gang kinds (no family validation) with same CRUD.**

**- \[ ] T5.6 `GET /persons/{id}/groups`; `GET /groups/{id}/tree`.**

**- \[ ] T5.7 Tests: validation accept/reject matrix, move without duplication, effective members after moves, depth limit, same-person-in-two-subgroups rejected, group link round trip.**

**\*\*DoD:\*\* all rules enforced at API level (not just UI); tests above pass.**



**### PHASE 6 — Notes \& Feed**

**- \[ ] T6.1 Models + migrations: `notes`, `note\_mentions` (+ indexes in §5.2).**

**- \[ ] T6.2 `utils/mentions.py` complete (extract/to\_plain/rewrite) + tests.**

**- \[ ] T6.3 Notes service: CRUD, exactly-one-target, mention rebuild, `rank\_ts`, `search\_text`, money rules, resolve/pin endpoints.**

**- \[ ] T6.4 Profile notes listing with the §8.5 sort + cursor.**

**- \[ ] T6.5 Feed endpoint with tabs, filters (person/location/category) and keyset cursor.**

**- \[ ] T6.6 Tests: ranking order scenarios (urgent beats newer normal for 5 days then sinks; resolving drops boost), cursor continuity with 1,000 notes (no duplicates/gaps), profile sort, mentions rebuild after edit, money-note validation.**

**\*\*DoD:\*\* feed pagination verified with large data; feed page < 250 ms on seeded 100k notes.**



**### PHASE 7 — Search**

**- \[ ] T7.1 Omni search service per §9.2 (tokenization, AND→OR fallback, source weights, caps).**

**- \[ ] T7.2 Snippet/highlight builder (offset-safe, HTML-escaped) + tests with Bengali text and phonetic variants.**

**- \[ ] T7.3 Router `/search/omni`; combine location resolution as a source.**

**- \[ ] T7.4 Finish `/search/location` lists for groups.**

**- \[ ] T7.5 Perf pass: `EXPLAIN ANALYZE` on 100k notes; add/adjust indexes; record timings.**

**- \[ ] T7.6 Tests: person once with multiple note hits and correct `total\_matches`; relationship-note hit; phone hit; spelling-tolerant name hit; empty/short query handling.**

**\*\*DoD:\*\* omni < 500 ms p95 on demo data; all tests pass.**



**### PHASE 8 — Web app core**

**- \[ ] T8.1 App shell: routing, auth flow (login, refresh, logout), layout, i18n, theme, API client with interceptors; `openapi-typescript` generation script.**

**- \[ ] T8.2 People list + person form (with live duplicate warning) + location pickers (division→district→upazila cascade + para/village).**

**- \[ ] T8.3 Person profile: header, Notes tab (sorted), Relations tab (add/edit relationship dialog with type catalog), Institutions tab, Groups tab.**

**- \[ ] T8.4 Feed page: composer, tabs, infinite scroll, location filter, pin/resolve.**

**- \[ ] T8.5 Omni search UI (nav bar + results page) and location search results.**

**- \[ ] T8.6 Institutions pages; Family Groups pages (tree, move member, group links).**

**- \[ ] T8.7 Bulk import wizard; photo upload with client-side preview.**

**- \[ ] T8.8 Settings (password, 2FA, language/theme). (Backup UI is added in Phase 13.)**

**- \[ ] T8.9 Component tests for critical flows (login, add note with mention, add relationship, feed infinite scroll).**

**\*\*DoD:\*\* an owner can run the full daily workflow in the browser (add persons, relationships, notes, groups; search; read feed); typecheck/lint/tests pass; Bengali renders correctly.**



**### PHASE 9 — Graph engine \& visualization**

**- \[ ] T9.1 `GraphStore` with version check (§10.1) + memory measurement on demo data.**

**- \[ ] T9.2 Algorithms (§10.2): BFS, strongest path (Dijkstra), closeness, influence, AA, communities. \*\*Unit tests on handcrafted fixtures\*\* (Appendix A).**

**- \[ ] T9.3 Graph endpoints (§10.3) with caps and filters.**

**- \[ ] T9.4 Frontend Graph page: Ego Radial View with progressive expand, Inspector Drawer, visual language (§16.3).**

**- \[ ] T9.5 Family Sub-group View (nested group nodes).**

**- \[ ] T9.6 Path Finder UI with Spotlight Dimming; strongest/shortest toggle; path hop list.**

**- \[ ] T9.7 Category/strength layer filter.**

**- \[ ] T9.8 Perf: ego depth-2 < 400 ms, path < 300 ms on demo data.**

**\*\*DoD:\*\* all four modes work with real data; no UI freeze at 300 nodes; algorithm tests pass.**



**### PHASE 10 — Suggestions \& link prediction**

**- \[ ] T10.1 `constants.py` populated with all weights/thresholds from §11.**

**- \[ ] T10.2 Profile auto-suggestion (§11.1) + API + tests.**

**- \[ ] T10.3 Group member \& person→group suggestions (§11.2) + API + tests.**

**- \[ ] T10.4 Family inference rule engine (§11.3) with parametrized tests for \*\*every row\*\* of the rule table + uncle/aunt labels.**

**- \[ ] T10.5 Secret-link prediction (§11.4) + tests (hub down-weighting, institution overlap, household signal).**

**- \[ ] T10.6 Dismiss mechanism (§11.6) + tests (dismissed never returns; undo restores).**

**- \[ ] T10.7 Frontend: Suggestions tab with reasons chips, "Add relation / Add to group" one-click flows, Dismiss; trigger group suggestions after sub-group creation.**

**\*\*DoD:\*\* every suggestion carries confidence+reasons+evidence; dismissed items stay hidden; suggestions < 800 ms.**



**### PHASE 11 — Signed graph, behavior \& dossier**

**- \[ ] T11.1 Signed-graph alerts (§12.2.1–2) + tests (double agent fixtures).**

**- \[ ] T11.2 Community clustering suggestion (§12.2.3) + stress clusters.**

**- \[ ] T11.3 Duplicate finder + \*\*merge\*\* (transactional, all re-pointing rules) + tests (collision handling, mention rewrite, history).**

**- \[ ] T11.4 Behavioral metrics (§12.3) each with unit tests using time-travel fixtures (`freezegun`).**

**- \[ ] T11.5 Time-pattern analysis (§12.4) + tests.**

**- \[ ] T11.6 `DossierGenerator` interface + `RuleBasedDossier` + cache (§12.5) + tests (every statement has evidence; cache hit/invalidate).**

**- \[ ] T11.7 Frontend: Insights tab, Alerts page, Dossier view with clickable evidence (opens note), merge wizard.**

**\*\*DoD:\*\* all metrics return `{value,n,confidence,explanation,evidence}`; low-sample cases show "insufficient data"; dossier regenerates only on change.**



**### PHASE 12 — Decision engine**

**- \[ ] T12.1 Shared context builder (`closeness`, `Tie`, `influence\_norm`, reliability map) with per-request caching.**

**- \[ ] T12.2 Conflict Ripple (§13.1) + tests on a hand-built graph where expected crossfire values are computed by hand.**

**- \[ ] T12.3 Alliance \& Deal Ripple (§13.2) + tests.**

**- \[ ] T12.4 Financial Risk Radar (§13.3) + tests (single debtor, chain, overdue).**

**- \[ ] T12.5 Mediator Finder (§13.4) + tests (exclusion of conflicted mediators).**

**- \[ ] T12.6 Frontend Decision Lab with Spotlight integration; clear "estimate" disclaimers.**

**\*\*DoD:\*\* numeric results reproducible by tests; each output lists reasons; UI shows ranked lists and highlights on graph.**



**### PHASE 13 — Backup, sync API \& hardening**

**- \[ ] T13.1 Encrypted export (streaming AES-256-GCM, Argon2id) + restore (replace/merge) + \*\*round-trip \& tamper tests\*\* (flip a byte → rejected; wrong password → rejected).**

**- \[ ] T13.2 Settings UI for backup download / restore upload with progress and warnings.**

**- \[ ] T13.3 Sync `pull` \& `push` (§14.1) incl. LWW, ordering, server-side re-validation + \*\*two-client simulation test\*\* (concurrent edits, delete vs edit, offline create).**

**- \[ ] T13.4 Security pass: checklist §17.1 (headers, CORS, rate limits, log scrubbing); dependency audit (`pip-audit`, `npm audit`).**

**- \[ ] T13.5 Perf pass with `bench.py` on 10k/50k/100k data; fix regressions; record table in PROGRESS.md.**

**- \[ ] T13.6 Deployment: Dockerfile, `docs/DEPLOY.md` step-by-step (Neon DB + extensions, R2 bucket \& token, backend host env vars \& migration on start, Cloudflare Pages build, CORS, keep-alive cron).**

**- \[ ] T13.7 Final regression: full test suite, fresh-install walkthrough from `README.md`.**

**\*\*DoD:\*\* backup restores perfectly into an empty DB; sync tests pass; deployed staging works end-to-end; all §17.2 targets met or documented exceptions.**



**### PHASE 14 — (Later) Mobile app**

**Out of scope until the owner requests it. Plan: React Native + Expo + `expo-sqlite` (FTS5 `trigram` or `unicode61 categories 'L\* N\* Co M\*'` tokenizer on folded text — \*\*spike first\*\*), local-first reads/writes, sync via §14.1, graph via Skia/SVG, port of §10.2 algorithms to TypeScript (`web/src/lib/graph`) reused by mobile.**



**### PHASE 15 — (Later) LLM \& semantic matching**

**Optional. Add `vector` extension + embeddings (e.g., multilingual small model via `fastembed`), semantic note matching, and an `LlmDossierGenerator` implementing the existing interface. Must stay optional (system works without it).**



**---**



**## 19. TESTING STRATEGY**



**- \*\*Backend:\*\* `pytest` with a real Postgres (Docker/CI service), per-test transaction rollback fixtures. Layers: unit (pure algorithms/utils), service (rules), API (httpx `TestClient`). Coverage target ≥ 80% overall, ≥ 90% for `utils/` and `graph/` and rule engines.**

**- \*\*Property tests (hypothesis, optional but recommended):\*\* `fold` length-preservation; relationship swap/inverse involution; cursor pagination has no duplicates/gaps.**

**- \*\*Fixtures:\*\* `tests/fixtures/graphs.py` with the handcrafted graphs in Appendix A (explicit expected outputs).**

**- \*\*Frontend:\*\* vitest + Testing Library for critical flows; manual QA checklist in `docs/PROGRESS.md` per phase.**

**- \*\*No flaky tests:\*\* freeze time (`freezegun`), fixed random seeds.**



**---**



**## APPENDIX A — Handcrafted test graphs (write these as fixtures)**



**\*\*A1 Family:\*\* `Grandpa(G, male)`; `G parent→ Father(F, male)`; `G parent→ Uncle(U, male)`; `F parent→ Me`; `F parent→ Sis`; `U parent→ Cousin(C)`; `F spouse Mom`; no sibling edge between F and U, none between Me and Sis, none between Me and C.**

**Expected inferences: `sibling(F,U)` (conf 0.90), `sibling(Me,Sis)` (0.90), `uncle\_aunt(U→Me)` paternal চাচা (0.90), `cousin(Me,C)` (0.90, via `child→uncle\_aunt`), `grandparent(G→Me)` (0.95), `parent(Mom→Me)` (0.70, spouse∘parent), `sibling\_in\_law` none.**



**\*\*A2 Signed triangle:\*\* persons `Owner, A, B, X`: `Owner–A friend (4)`, `X–Owner friend (4)`, `X–A friend (4)`, `Owner–B enemy (4)`, `X–B friend (4)`. Expected alert: \*\*double agent X\*\* between `Owner` and `B` (severity high), unstable triangle `(X, Owner, B)`.**



**\*\*A3 Conflict ripple:\*\* `Owner–P1 family (5)`, `P1–T friend (5)`, `Owner–P2 friend (3)`, `P2–T business partner (2)`, `Owner–T` none. With `w = strength/5`: `closeness(P1)=1.0`, `Tie(T,P1)=1.0` → `crossfire(P1)=1.0`; `closeness(P2)=0.6`, `Tie(T,P2)=0.4` → `crossfire(P2)=0.24`. P1 classified `family`, P2 `friend`. Assert exactly these values.**



**\*\*A4 Strongest vs shortest path:\*\* `A–B (strength 5)`, `B–C (5)`, `C–D (5)` and a direct `A–D (strength 1)`. Shortest = `A–D` (1 hop); strongest = `A–B–C–D` (`1.0` vs `0.2`).**



**\*\*A5 Financial chain:\*\* Owner receivable 100,000 from X (overdue); X creditor of Y with Y unreliable (reliability 20, overdue). Verify `p\_chain(X) > p\_default(X)` and `expected\_loss = amount × p\_chain` to 2 decimals.**



**---**



**## APPENDIX B — Glossary (bn ↔ en)**



**| বাংলা | English | Used as |**

**|---|---|---|**

**| ইগো নোড | Ego node (`is\_self`) | system owner's own person |**

**| আনুষঙ্গিক সম্পর্ক | Relationship | `relationships` |**

**| প্রতিষ্ঠান | Institution | `institutions` |**

**| ফ্যামিলি গ্রুপ / সাব-গ্রুপ | Family group / sub-group | `family\_groups` |**

**| রাজনৈতিক সার্কেল | Political circle | `kind=political\_circle` |**

**| বন্ধুদের গ্রুপ | Friend gang | `kind=friend\_gang` |**

**| ডাবল এজেন্ট | Double agent | alert type |**

**| পাওনা / দেনা | Receivable / Payable | `money\_direction` |**

**| আন-রিজলভড | Unresolved | `is\_resolved=false` |**



**---**



**## APPENDIX C — Definition of "Done" for the whole project**

**1. All phases 0–13 DoD satisfied; Phase 14–15 untouched or explicitly requested.**

**2. Fresh clone → `README.md` instructions → working local system in < 15 minutes.**

**3. Deployed on free tiers with backup/restore verified.**

**4. `docs/PROGRESS.md` shows every checklist ticked with performance table and known limitations.**

**````**



**---**



**## ব্যবহারের নিয়ম**



**\*\*১. ফাইল সেভ:\*\* উপরের পুরো ব্লকটি `PROJECT\_SPEC.md` নামে প্রজেক্টের রুটে রাখুন।**



**\*\*২. AI-কে প্রথম prompt (copy-paste):\*\***

**```**

**Read PROJECT\_SPEC.md completely. Follow Section 0 rules strictly.**

**Start with Phase 0 only. After finishing Phase 0, verify its DoD,**

**update docs/PROGRESS.md, then stop and report. Do not begin Phase 1**

**until I say "continue".**

**```**



**\*\*৩. পরবর্তী ধাপে:\*\* প্রতিটি phase শেষে আপনি যাচাই করে "continue, Phase N" বলবেন। Flash মডেলকে একসাথে বেশি কাজ দিলে মান কমে, তাই এক phase করে এগোনোই ভালো।**



**## আমি যেসব সিদ্ধান্ত নিয়েছি (পছন্দ না হলে বলুন)**

**- \*\*Dossier\*\* এখন rule-based (template + note\_id প্রমাণ)। পরে LLM যোগ করলে `DossierGenerator` interface-এ শুধু নতুন class বসবে।**

**- \*\*Feed ranking\*\* এ `rank\_ts = created\_at + boost` (Urgent +১২০ ঘণ্টা, Important +৪৮ ঘণ্টা) ব্যবহার করেছি। এতে cursor-pagination নির্ভুল থাকে এবং আলাদা background job লাগে না।**

**- \*\*Family group validation:\*\* group-এর tree-তে আগে থেকে সদস্য থাকলে নতুন ব্যক্তিকে অন্তত একজন সদস্যের সাথে family relation থাকতে হবে। আপনার মূল লেখার অর্থ যদি অন্যরকম হয়, সেটি জানান।**

**- \*\*Mobile app\*\* এই spec-এ Phase 14, তবে sync-ready schema ও sync API Phase 13-এই হবে।**

**- \*\*সব weight ও threshold\*\* একটি `constants.py`-তে থাকবে, ফলে পরে সহজে tune করা যাবে।**




````