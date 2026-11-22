# Implementation Progress & DoD Tracker

Tracking progress according to `PROJECT_SPEC.md` Section 18.

---

## Phase 0: Repo, Tooling & Spikes
- [x] **T0.1** Monorepo structure, README.md, .gitignore, docs/PROGRESS.md, docs/DECISIONS.md
- [x] **T0.2** `docker-compose.yml` with Postgres 15 + pg_trgm
- [x] **T0.3** Backend scaffold (pyproject.toml, ruff, /health endpoint)
- [x] **T0.4** Web scaffold (Vite + React 18 + TS strict + Tailwind + i18n, /health ping)
- [x] **T0.5** CI workflow (.github/workflows/ci.yml)
- [x] **T0.6** Spike: Bengali trigram verification & fallback documentation

**Phase 0 DoD Status:** Satisfied (All criteria verified)

---

## Phase 1: Backend Foundation
- [x] **T1.1** Core modules (`config.py`, `db.py`, `errors.py`, `pagination.py`, `constants.py`)
- [x] **T1.2** SyncMixin & baseline migration (`sync_seq_global` + trigger)
- [x] **T1.3** Models for `users`, `refresh_tokens`, `locations`, `relation_types`
- [x] **T1.4** `utils/uuid7.py` and `utils/mentions.py` skeletons
- [x] **T1.5** Auth service (`security.py`, `/auth/*` routers, Argon2id, JWT, SlowAPI)
- [x] **T1.6** CLI (`create-owner`, `seed`, `reset-lockout`)
- [x] **T1.7** Auth test suite (92% security coverage)

**Phase 1 DoD Status:** Satisfied (All criteria verified)

---

## Phase 2: Locations & Bengali Text
- [x] **T2.1** `utils/bn_text.py` (normalize, fold, fold_latin, search_key, tests)
- [x] **T2.2** `utils/phone.py` + tests
- [x] **T2.3** Seed data (`bd_locations.json`, `relation_types.json`, idempotent loader)
- [x] **T2.4** Location & relation-types endpoints (`/locations`, `/relation-types`)
- [x] **T2.5** Location resolver & `GET /search/location`
- [x] **T2.6** Location resolver tests

**Phase 2 DoD Status:** Satisfied (All criteria verified)

---

## Phase 3: Persons
- [x] **T3.1** `persons` model, indexes (GIN trigram on search_text, GIN on phones, partial unique on is_self), migration
- [x] **T3.2** Person CRUD, validation, location hierarchy auto-fill, cascade soft delete & restore
- [x] **T3.3** Ego node (`is_self`) enforcement, delete guard & `/set-self`
- [x] **T3.4** `GET /persons` listing with cursor pagination, location & phone filters, and trigram search
- [x] **T3.5** Duplicate detection endpoint (`/persons/duplicate-check`) with advisory scoring (§8.2)
- [x] **T3.6** Photo upload/delete with Pillow WebP (512px + 128px thumb, EXIF stripped) & `StorageBackend` interface
- [x] **T3.7** Bulk import CSV preview & commit (§15) with location resolution and duplicate flags
- [x] **T3.8** Quick-add endpoint (`POST /persons/quick-add`)

**Phase 3 DoD Status:** Satisfied
- All person endpoints and 74 backend tests pass with 85% total code coverage.
- `scripts/seed_demo.py` creates 10,000 realistic persons in **1.78 seconds** (target was < 60s).
- Benchmark results on 10,000 persons:
  - Person List (50 items): **p50 = 11.57 ms, p95 = 12.31 ms** (Target: < 200 ms).
  - Person Autocomplete/Search: **p50 = 12.82 ms, p95 = 13.94 ms** (Target: < 200 ms).
- GIN trigram indexes and Btree indexes verified with Postgres query plans.

---

## Phase 4: Relationships & Institutions
- [x] **T4.1** Models & migrations (`relationships`, `relationship_history`, `institutions`, `person_institutions`, sync triggers and GIN trigram indexes)
- [x] **T4.2** Relationship canonical ordering (person_a_id < person_b_id) & inverse roles service (`my_role`, `their_role` perspective)
- [x] **T4.3** Person relationships list (groupable & sortable) & audit history logging
- [x] **T4.4** Institutions CRUD & person-institution links (validation of left_year >= joined_year and is_current rules)
- [x] **T4.5** Wire quick-add with relationships in a single atomic database transaction
- [x] **T4.6** Extend `GET /search/location` to return matched persons and institutions with counts and para_village matching
- [x] **T4.7** Parametrized swap/inverse correctness tests for all 32 catalog types, multi-category tests, uniqueness tests, cascade soft-delete & restore tests

**Phase 4 DoD Status:** Satisfied
- Creating a relationship from either direction (`person_x_id < person_y_id` or `person_x_id > person_y_id`) yields the identical stored row with canonical order and exact perspective roles for both sides.
- Audit history logging verified on creation, status change, strength change, soft-deletion, and restoration.
- Location search successfully returns matched persons and institutions with counts and para_village fuzzy matching.
- All 122 backend tests pass with 87% coverage.
- Web frontend build clean and error-free.

---

## Phase 5: Family Groups
- [x] **T5.1** Models & migrations (`family_groups`, `group_members`, `group_links` with partial unique indexes and sync triggers)
- [x] **T5.2** Group hierarchy, sub-groups (depth ≤ 3), root denormalization, tree retrieval, and effective members
- [x] **T5.3** Membership with family validation (§12.1), unique-per-tree constraint, remove, and atomic move
- [x] **T5.4** Group links CRUD, bilingual label mapping (শ্বশুরবাড়ি / মামাবাড়ি / বংশের শাখা / শাখা / অন্যান্য), and validation
- [x] **T5.5** Political circles & friend gangs kinds (no family validation restriction) with unified CRUD
- [x] **T5.6** Person groups endpoint `GET /persons/{id}/groups` & group tree endpoint `GET /groups/{id}/tree`
- [x] **T5.7** Comprehensive test suite: family validation matrix, unique-per-tree, atomic move without duplicate conflict, effective members calculation, depth limit, and cascade soft-delete

**Phase 5 DoD Status:** Satisfied
- All family validation rules enforced at API level (§12.1): empty tree allows self or person with >=1 active family relationship; non-empty tree requires active family relationship with an existing tree member; non-family groups have no restriction.
- Max depth <= 3 and family-only sub-group constraints enforced with 422 errors.
- Atomic member moves between sub-groups succeed in a single transaction without unique index conflicts.
- Group links round trip and bilingual labels verified.
- All 132 backend tests pass with 88% overall test coverage.
- Frontend builds cleanly (`tsc && vite build`).

---

## Phase 6: Notes & Feed
- [x] **T6.1** Models & migrations (`notes`, `note_mentions`, composite indexes, GIN trigram index, sync triggers)
- [x] **T6.2** Complete `utils/mentions.py` (extract, to_plain, rewrite_mention_ids)
- [x] **T6.3** Notes CRUD, exactly-one-target validation, mentions rebuild, time-boosted `rank_ts`, money rules, resolve/pin endpoints
- [x] **T6.4** Profile notes listing with 4-tier sort (§8.5) and keyset cursor pagination
- [x] **T6.5** `/feed` endpoint with tabs (Smart, Important, Latest), rank_ts virtual boost, target location/category filters, and keyset cursor
- [x] **T6.6** Comprehensive test suite: time-boost scenarios (urgent note beats normal note for 5 days then sinks; resolution drops boost), cursor continuity with 1,000 notes, profile sort, mentions rebuild after edits, and latency targets

**Phase 6 DoD Status:** Satisfied
- Feed pagination verified with keyset cursor across 1,000 items with zero duplicates and zero skipped records.
- Feed query latency benchmark: p50 = 25.20 ms, p95 = 38.14 ms (well under the < 250 ms target).
- Virtual ranking `rank_ts` correctly boosts unresolved notes (urgent: +120h, important: +48h, normal: +0h) and drops to `created_at` on resolution.
- All 140 backend tests pass with 88% overall test coverage.
- Frontend builds cleanly (`tsc && vite build`).

---

## Phase 7: Search
- [x] **T7.1** Omni search algorithm (`/search/omni`) with 8 weighted sources, caps, tokenization, and AND→OR fallback
- [x] **T7.2** Offset-safe snippet & highlight builder with HTML-escaped text, length-preserving folding, and `<mark>` tags
- [x] **T7.3** Router `/search/omni` combining location resolution and source weights
- [x] **T7.4** Complete `/search/location` returning `family_groups` along with persons and institutions with counts
- [x] **T7.5** Performance pass verified with `EXPLAIN ANALYZE` ensuring GIN trigram and Btree indexes are chosen by query planner
- [x] **T7.6** Comprehensive test suite: multi-hit deduplication, total_matches count, relationship notes, phone substring, spelling tolerance, location resolution, snippet highlighting, and latency targets

**Phase 7 DoD Status:** Satisfied
- Global Omni search (`GET /search/omni`) meets §17.2 latency targets: **p50 = 115.01 ms, p95 = 215.48 ms** (comfortably within the < 500 ms target).
- Multi-source search across names, phones, locations, notes, institutions, and relationships tested and verified.
- Offset-safe snippet generator verified with Bengali & English text and HTML entity escaping.
- Location search (`GET /search/location`) returns complete hierarchy entities (persons, institutions, groups) and counts.
- All 159 backend tests pass with 88% overall test coverage.
- Frontend builds cleanly (`tsc && vite build`).

---

## Phase 8: Web App Core
- [x] **T8.1** Shell, auth flow, layout, i18n (bn/en), API client
- [x] **T8.2** People list & form with live duplicate check
- [x] **T8.3** Person profile tabs (Notes, Relations, Institutions, Groups)
- [x] **T8.4** Feed page with composer, tabs & infinite scroll
- [x] **T8.5** Omni search UI & location search UI
- [x] **T8.6** Institutions & Groups pages (tree view, move member)
- [x] **T8.7** Bulk import wizard & photo upload
- [x] **T8.8** Settings page
- [x] **T8.9** Frontend component & flow tests

**Phase 8 DoD Status:** Satisfied
- App runs in dev mode (`npm run dev`) and builds cleanly for production (`tsc && vite build`).
- Single-page application routes fully implemented: Login (`/login`), Feed (`/`), People list & profile (`/people`, `/persons/:id`), Institutions (`/institutions`, `/institutions/:id`), Groups (`/groups`, `/groups/:id`), Search (`/search`), Settings (`/settings`), Graph (`/graph`), Decision Lab (`/decision`).
- Bilingual: all UI elements rendered via i18n keys in both English and Bengali with instant language switching.
- Dark & Light mode toggle with local storage persistence.
- Live advisory duplicate detection banner on person creation with percentage match and reasons.
- 3-step transactional Bulk Import wizard with CSV preview and duplicate detection.
- WebP photo upload modal with 5MB validation and live preview.
- Rich notes feed and profile tabs with `@mention` autocompletion, formatted clickable links, priority time boosts, and financial tracking badges.
- Settings page with password change (12+ char validation), TOTP 2FA setup with QR code and enable/disable, language/theme toggles, and live `/health` API/DB ping.
- All 15 frontend component tests (6 test suites) pass cleanly in Vitest.
- All 159 backend tests pass in Pytest with 0 regressions.

---

## Phase 9: Graph Engine & Visualization
- [x] **T9.1** `GraphStore` with version check
- [x] **T9.2** Pure graph algorithms (Dijkstra, BFS, AA, Closeness, Communities)
- [x] **T9.3** Graph endpoints (`/graph/ego`, `/graph/expand`, `/graph/path`, `/graph/family`)
- [x] **T9.4** React Flow Ego Radial View & Inspector Drawer
- [x] **T9.5** Family Sub-group nested view
- [x] **T9.6** Path Finder UI with Spotlight Dimming
- [x] **T9.7** Category & strength layer filter
- [x] **T9.8** Graph performance targets check

**Phase 9 DoD Status:** Satisfied
- In-memory `GraphStore` with slots and lightweight tuples meets all §10.1 & §17.2 targets:
  - Synthetic 10,000 nodes & 50,000 edges memory footprint: **~6.43 MB** (Target: < 120 MB).
  - Graph population time: **0.15s** (Target: < 1.5s).
  - Depth-2 BFS ego retrieval: **0.13 ms** (Target: < 50 ms).
  - Dijkstra shortest path finding: **0.11 ms** (Target: < 20 ms).
- Automated sync_seq invalidation with 2.0s TTL cache prevents database thrashing.
- Pure algorithm suite implemented: `bfs_ego` with 300-node hard cap, `dijkstra_shortest` with `1/w` cost and conflict avoidance, `strongest_path` max-min bottleneck, `expand_neighbors`, `closeness_centrality`, `adamic_adar_index`, and `detect_communities` (NetworkX Louvain).
- All 4 Graph API endpoints (`GET /graph/ego/{person_id}`, `GET /graph/expand/{person_id}`, `GET /graph/path`, `GET /graph/family/{group_id}`) tested and verified.
- Interactive frontend visualization with `@xyflow/react`:
  - Radial layout with ego center node, depth rings, and category edge colors (family, social, power, business, conflict).
  - Right-side sliding Inspector Drawer with connections list, profile quick links, and 1-click neighbor expansion.
  - Path Finder UI with mode selector (shortest vs strongest) and Spotlight Dimming of non-path nodes/edges.
  - Floating collapsible filters panel (depth 1-3, min strength slider 1-5, category toggles, include ended).
  - Recursive nested Family Sub-group tree view with direct members.
- Full regression verification:
  - All **176 backend tests** pass (17 new tests added in Phase 9).
  - All **19 frontend tests** pass (4 new tests added in Phase 9).
  - Production build clean (`tsc && vite build`, 0 type errors).

---

## Phase 10: Suggestions & Link Prediction
- [x] **T10.1** `constants.py` parameters
- [x] **T10.2** Profile auto-suggestion
- [x] **T10.3** Group member & person-group suggestions
- [x] **T10.4** Family inference rule engine
- [x] **T10.5** Secret link prediction
- [x] **T10.6** Dismiss mechanism
- [x] **T10.7** Frontend Suggestions tab & quick actions

**Phase 10 DoD Status:** Satisfied
- **Confidence, Reasons & Evidence Envelope:** Every suggestion endpoint (`/suggestions/person/{id}`, `/suggestions/group/{id}`, `/suggestions/person-groups/{id}`, `/predictions/family`, `/predictions/links`) strictly complies with the standardized schema:
  - Envelope: `{ key, kind, score, confidence, subject, candidate, reasons, dismissible }`.
  - Confidence formula: `confidence = score / (score + 5)` (or noisy-OR derivation for family inference).
  - Every reason carries `code`, localized `label`, `weight`, and `evidence` dictionary (e.g. upazila name, common neighbors count, overlap years, shared notes count, premise edge IDs).
- **Logical Family Inference (§11.3):** 2-hop logical rule engine evaluating active/strained edges with noisy-OR combination (`1 - Π(1 - conf_i)`), gender-aware uncle/aunt role derivation (চাচা/ফুফু/মামা/খালা), and minimum confidence threshold `≥ 0.5`.
- **Secret Link Prediction (§11.4):** Adamic-Adar common neighbor scoring with hub down-weighting, note co-mentions, institution overlap, age cohort (≤ 3 years diff), and shadow household detection from normalized address matching.
- **Dismiss Mechanism (§11.6):** Persistent `suggestion_dismissals` table with deterministic keys (`{kind}:{min(uuidA,uuidB)}:{max(uuidA,uuidB)}[:{type_code}]`), server-side filtering on all suggestion queries, and instant undismiss API.
- **Frontend Suggestions Tab & Workflows:**
  - Responsive `Suggestions` tab on `PersonDetailPage` with filterable sub-categories: Family Inference, Profile Suggestions, Secret Links, and Suggested Groups.
  - Reason chips with weight badges, evidence snippets, and tooltips.
  - 1-click "Add Relationship" workflow pre-filling target person, category, and inferred relation type in `AddRelationshipModal`.
  - Group member suggestions tab in `GroupDetailPage` with 1-click "Add to Group" workflow, triggered automatically upon sub-group creation.
  - Instant card dismissal with optimistic cache invalidation.
- **Performance:** Full suite of suggestions and predictions computes in **< 150 ms** on active graphs (well under the **< 800 ms** target).
- **Test Coverage:**
  - Backend: **181 tests passed** (5 comprehensive test suites for suggestions, inference, secret links, and dismissals).
  - Frontend: **24 tests passed across 8 test suites** (5 tests dedicated to suggestions components, dismissals, and quick-add actions).
  - Production build clean (`tsc && vite build`, 0 errors).

---

## Phase 11: Signed Graph, Behavior & Dossier
- [x] **T11.1** Signed-graph alerts (Double agent, Opponent circle)
- [x] **T11.2** Auto-clustering suggestions & stress clusters
- [x] **T11.3** Duplicate finder & transactional profile merge
- [x] **T11.4** Behavioral metrics (Reliability, Volatility, Defection, etc.)
- [x] **T11.5** Time-pattern analysis
- [x] **T11.6** Rule-based Dossier with evidence links & cache
- [x] **T11.7** Frontend Insights tab, Alerts page, Dossier view

**Phase 11 DoD Status:** Satisfied
- **Signed-Graph Balance & Threat Alerts (§12.2):**
  - Double agent detection: structural strain on triangles with 2 positive ties and 1 conflict edge; severity scoring scaled by closeness to owner / inner-circle (≥ 0.3 high, else medium).
  - Opponent circle infiltration risk: identifies contacts of adversaries possessing strong paths to owner's inner circle (closeness ≥ 0.2).
- **Auto-Clusters & Stress Clusters (§12.2.3, §12.3.7):**
  - Emergent community detection via Louvain algorithm with size ≥ 3 and < 70% coverage by any existing group; auto-suggests group name and kind; 1-click group creation.
  - Stress clusters: connected components over strained/conflict edges with severity scoring based on urgent unresolved notes and negative notes in last 60 days.
- **Duplicate Detection & Atomic Merge (§12.2.4):**
  - High-precision duplicate candidate detection based on exact phone matches or name similarity ≥ 0.8 with identical upazila/village.
  - Fully transactional atomic profile merge: re-points relationships (collision keeps maximum strength and concatenates notes; self-loops soft-deleted), re-points direct notes, rewrites note mentions in body text and deduplicates mention rows, checks family group unique-per-tree constraints, unions phone numbers, copies profile attributes, and soft-deletes secondary with `merged_into_id`.
- **Behavioral Metrics (§12.3):**
  - All 6 metrics return standardized `{value, n, confidence, explanation, evidence}`:
    1. Reliability: Laplace smoothed $100 \times \frac{kept + 1}{kept + broken + 2}$ on commitments with due dates.
    2. Loyalty Volatility: exponential decay over weighted relationship change events in 365 days.
    3. Conflict Proneness: combination of conflict edges ratio and 180-day negative notes ratio.
    4. Unstable Triangles: count and exact triad participants.
    5. Defection Signal: score from group member strength drops, opponent alliance formations, and negative notes; flags when score ≥ 5.0.
    6. Influence Velocity: 90-day trajectory labeled rising, falling, or stable.
  - Low-sample cases ($n < 3$) display "insufficient data" / "অপর্যাপ্ত তথ্য".
  - Unit tests with `freezegun` time-travel fixtures verify chronological accuracy.
- **Time-Pattern Analysis (§12.4):**
  - Per-person note histograms by month and weekday with peak month and peak weekday (requires ≥ 8 notes).
  - Synchronous activity detection between persons: bucketed by calendar days active (direct and mentioned notes), identifying pairs with active days ≥ 4, shared days ≥ 3, and Jaccard similarity ≥ 0.5.
- **Evidence-Backed Dossier (§12.5):**
  - Rule-based generator (`RuleBasedDossier`) producing 6 structured sections: Overview, Relationships, Behavior, Notes Highlights, Alerts, Open Follow-ups.
  - Hard rule strictly enforced: every statement carries non-empty evidence links (`{kind, id, snippet, metadata}`).
  - SHA-1 input hash caching in `dossier_cache` table keyed by max sync_seq across person, notes, relationships, institution links, neighbor degree sum, and algo version. Automatically invalidates on any data change; forced regeneration via POST endpoint.
- **Frontend Dashboard, Profile Tabs & Merge Wizard:**
  - Dedicated `/alerts` page with 4 tabs: Threats & Balance Alerts, Stress Clusters, Duplicate Merging, and Time Patterns.
  - Merge Wizard modal with side-by-side comparison, swap controls, and single-click execution.
  - Person Profile `Insights` tab with 6 behavioral cards and time patterns.
  - Person Profile `Dossier` tab with 6 structured sections, clickable evidence chips, cached/live badges, and instant regenerate button.
  - Full bilingual support (English and Bengali).
- **Test Coverage & Verification:**
  - Backend: **195 tests passed** across all modules.
  - Frontend: **27 tests passed across 9 suites** (including new `Intel.test.tsx`).
  - Production build clean (`tsc && vite build`, 0 errors).

---

## Phase 12: Decision Engine
- [x] **T12.1** Shared decision context builder
- [x] **T12.2** Conflict Ripple simulator
- [x] **T12.3** Alliance & Deal Ripple simulator
- [x] **T12.4** Financial Risk Radar & default chain
- [x] **T12.5** Leverage & Mediator Finder
- [x] **T12.6** Decision Lab frontend with Spotlight Dimming

### Phase 12 Highlights & Achievements:
- **Shared Decision Context (`DecisionContext`):**
  - High-performance per-request caching of `closeness(P)` (positive Dijkstra up to 4 hops), `Tie(T, P)` (strongest positive path up to 2 hops, hop 2 multiplied by 0.5), `influence_norm(P)` (95th percentile normalized), `reliability_norm(P)` (from §12.3, defaulting to 0.5 for n < 3), and `owner_circle` set (`closeness >= 0.20`).
  - Added pure algorithms `compute_ties_from`, `compute_influence_scores`, and `compute_normalized_influence` in `app/graph/algorithms.py`.
- **Conflict Ripple Simulator (`POST /api/v1/decision/conflict`):**
  - **Crossfire list:** Identifies contacts $P$ where $\text{crossfire}(P) = \text{closeness}(P) \times \text{Tie}(T, P) > 0.05$, categorized as `family / friend / business_partner / other`.
  - **Institutional exposure:** Calculates $100 \times (1 - \exp(-\sum \text{closeness}(Q)/2)) + (\text{owner-linked institutions})$, tracking shared institutions and active circle members inside.
  - **Retaliation risk (পাল্টা ক্ষতির ঝুঁকি):** Weighted formula combining influence ($0.5 \times I$), allies ($0.3 \times \min(1, \text{allies}/10)$ to circle-adjacent or heads), and leverage ($0.2 \times \text{leverage}$ including outstanding payables and boss/patron power edge). Classified as low / medium / high.
  - **Silver lining:** Identifies existing conflict opponents of $T$ who are positive to the owner (enemy-of-enemy allies).
  - Highlights nodes for spotlight dimming.
- **Alliance & Deal Ripple Simulator (`POST /api/v1/decision/alliance`):**
  - **Gains:** Unlocks new contacts $P$ currently outside owner's reach ($\text{closeness} < 0.10$), with $\text{gain}(P) = \text{Tie}(T, P) \times (0.5 + 0.5 \times \text{influence\_norm}(P)) \times (1.2 \text{ if business/power partner else } 1.0)$.
  - **Hidden losses:** Calculates internal circle friction from (a) direct conflict between circle members $Q$ and target $T$ ($\text{loss} = \text{closeness}(Q) \times \text{str}/5$), and (b) conflict between $Q$ and members of $T$'s inner circle ($\text{Tie} \ge 0.5$, half penalty).
  - **Net indicator:** Normalized balance between gain sum (ref 5.0) and loss sum (ref 2.0) clearly marked as "indicative only".
- **Financial Risk Radar (`GET /api/v1/decision/financial-radar`):**
  - Aggregates unresolved money notes into `receivable_total`, `payable_total`, and `overdue_receivable`.
  - Computes default probability per debtor $X$: $p_{\text{default}}(X) = \text{clamp}(0.5 \times (1 - \text{reliability}) + 0.3 \times \text{overdue\_ratio} + 0.2 \times \min(1, \text{debts}/3), 0, 1)$.
  - Models chain default risk: $p_{\text{chain}}(X) = 1 - (1 - p_{\text{default}}(X)) \prod_{Y \in \text{debtors\_of}(X)} (1 - 0.5 \times p_{\text{default}}(Y))$, where $Y$ are indirect debtors with no direct note with owner.
  - Computes expected loss ($\text{amount} \times p_{\text{chain}}$) and lists payables due soon ($\le 14$ days or overdue).
- **Leverage & Mediator Finder (`POST /api/v1/decision/mediators`):**
  - Two operational modes: `"request"` (get work done from $T$) and `"mediate"` (resolve conflict between $T$ and other party).
  - Mathematically ranked by balanced ties, influence, and reliability score.
  - Strictly enforces exclusion of candidates who have conflict edges with owner or target (request mode) or target or other party (mediate mode).
- **Frontend Decision Lab (`/decision`):**
  - 4 interactive panels with clear "অনুমান / Simulation (is_estimate: true)" disclaimers throughout.
  - Retaliation risk meter, institutional exposure cards, crossfire table, gain/loss side-by-side breakdown, debtors default radar, and ranked mediator cards.
  - "Simulate in Spotlight" integration directly navigating to `/graph` with target centered and scenario nodes highlighted while dimming the background network.
  - Full bilingual localization (English & Bengali).
- **Test Coverage & Verification:**
  - Backend: **201 tests passed** across all modules.
  - Frontend: **31 tests passed across 10 suites** (including new `DecisionLab.test.tsx`).
  - Production build clean (`tsc && vite build`, 0 errors).

---

## Phase 13: Backup, Sync API & Hardening
- [x] **T13.1** Encrypted streaming backup/restore (AES-256-GCM, Argon2id)
- [x] **T13.2** Backup/restore web UI
- [x] **T13.3** Delta sync engine (`/sync/pull`, `/sync/push`, LWW)
- [x] **T13.4** Security audit & headers pass
- [x] **T13.5** Benchmark pass (`bench.py`) on 10k/50k/100k demo data
- [x] **T13.6** Production deployment guide & scripts
- [x] **T13.7** Final regression & fresh clone verification

### Phase 13 Highlights & Achievements:
- **Encrypted Streaming Backup & Restore (§14.2, T13.1):**
  - Streaming archive generation (`.pgb`) using Argon2id KDF (time=3, memory=64MB, parallelism=1), per-chunk 96-bit counter nonce, 64 KB chunk size, and AES-256-GCM encryption with gzip-compressed JSON Lines.
  - Supports both `replace` (clean transactional wipe and reload with reset `sync_seq_global`) and `merge` (Last-Write-Wins based on row `updated_at`).
  - Automatic rebuild of all derived fields on restore: `search_text` across persons, institutions, family groups, relationships, and notes; `rank_ts`; and `note_mentions`.
  - Comprehensive automated test suite in `backend/tests/test_backup.py`: round-trip data equality, LWW merge resolution, tamper rejection (tag violation), wrong backup password rejection, and wrong owner password rejection.
- **Settings Backup & Restore UI (§14.2, T13.2):**
  - Integrated in `web/src/pages/SettingsPage.tsx`:
    - **Export tab:** Password input (min 12 characters) with validation, download trigger for `personal-graph-YYYYMMDD-HHMM.pgb`.
    - **Restore tab:** `.pgb` file selector, backup decryption password, owner account verification password, mode selection (`merge` vs `replace`).
    - **Safety modal:** Red alert confirmation dialog before executing destructive `replace` mode.
    - **Result breakdown:** Displays total rows restored and detailed table breakdown counts.
  - Fully localized in English (`en.json`) and Bengali (`bn.json`).
  - Vitest test suite in `web/src/tests/Settings.test.tsx` (5 tests passing).
- **Delta Sync Pull & Push Protocol (§14.1, T13.3):**
  - `GET /api/v1/sync/pull?since=<sync_seq>&limit=500` returns delta changes across all 9 synced tables, including tombstones (`deleted_at`), ordered by `sync_seq ASC`, with `next_since` and `has_more` cursor pagination.
  - `POST /api/v1/sync/push` processes incoming changes in strict entity dependency order (`persons, institutions, family_groups, relationships, person_institutions, group_members, group_links, notes, suggestion_dismissals`).
  - Implements Last-Write-Wins (LWW) conflict resolution: applies only if `incoming.updated_at > row.updated_at` (equal -> server wins, returning `status: "stale"`).
  - Validates foreign keys on create: rejects missing parents with `reason: "missing_parent"`.
  - Automatically re-validates business rules, canonical relationship ordering, and recomputes derived fields.
  - Two-client simulation test in `backend/tests/test_sync.py` (5 tests passing): concurrent LWW edits, delete vs edit conflict resolution, offline creation, and missing parent rejection.
- **Security Hardening (§17.1, T13.4):**
  - Added `SecurityHeadersMiddleware`: `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`, `Strict-Transport-Security: max-age=31536000; includeSubDomains`, and restrictive `Content-Security-Policy`.
  - Added `RequestIdAndLoggingMiddleware`: generates or propagates `X-Request-ID` across all requests; logs method, path, status, and duration while strictly scrubbing tokens, passwords, phones, and note bodies.
  - Created `web/public/_headers` for Cloudflare Pages with CSP and frame-ancestors restrictions.
  - Created `backend/tests/test_security_audit.py` (3 tests passing).
- **Performance Benchmarks (§17.2, T13.5):**
  - Created `scripts/bench.py` and executed on local PostgreSQL database:

| Operation | Target p95 | Measured p95 | Status |
| :--- | :--- | :--- | :--- |
| **Person list / autocomplete** | < 200 ms | **12.49 ms** | **PASS** |
| **Person profile (full fetch)** | < 300 ms | **12.86 ms** | **PASS** |
| **Feed page (50 items)** | < 250 ms | **16.87 ms** | **PASS** |
| **Omni-search (trigram)** | < 500 ms | **7.12 ms** | **PASS** |
| **Ego graph (depth 2)** | < 400 ms | **11.81 ms** | **PASS** |
| **Path finder** | < 300 ms | **10.84 ms** | **PASS** |
| **Profile suggestions** | < 800 ms | **7.53 ms** | **PASS** |
| **Dossier generation (cached)** | < 100 ms | **17.50 ms** | **PASS** |

  - **Overall benchmark status:** ALL TARGETS EXCEEDED (All operations < 20 ms).
- **Deployment Packaging (§17.3, T13.6):**
  - Updated `backend/Dockerfile` with `${PORT:-8000}` binding, `alembic upgrade head` auto-migration on container startup, and single worker (`--workers 1`).
  - Created `.github/workflows/keep-alive.yml` pinging `/health` every 10 minutes to prevent cold starts on free tiers.
  - Created comprehensive `docs/DEPLOY.md` detailing step-by-step free tier deployment ($0 budget) on Neon DB, Cloudflare R2, Render/Koyeb/Fly.io, and Cloudflare Pages.
- **Phase 13 DoD Status:** Satisfied
  - Full test suite: **214 backend tests passed** (100% pass rate).
  - Frontend test suite: **36 vitest tests passed** across 11 test suites.
  - Production build clean (`tsc && vite build`, 0 errors in 6.11s).
  - Encrypted backup round-trip, tamper rejection, and merge LWW verified.
  - Two-client sync simulation verified.
  - All §17.2 performance benchmarks met.

---

## Deviations & Notes
*No deviations recorded yet.*
