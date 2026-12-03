# Architecture & Design Decisions Log

Format: Date, Question/Topic, Choice, Reason.

---

### 2026-11-22: Bengali Trigram Search Spike & Fallback Strategy (§7.4)

- **Question:** How does `pg_trgm` behave on Bengali text in the local development PostgreSQL environment vs. Linux/Cloud (Neon)?
- **Observation:**
  - Running through `psycopg` with UTF-8 client encoding in PostgreSQL 18.6 with extension `pg_trgm`:
    - `SELECT show_trgm('বাংলাদেশ');` successfully returns 8 trigrams: `['0xc8069b', '0x110e8d', '0x297a8d', '0x30bee0', '0x4a4782', '0x54ae57', '0x69f26e', '0x6b8a3b']`.
    - `SELECT similarity('বাংলাদেশ', 'বাংলদেশ');` produces `0.5000` as expected.
  - When running via non-UTF-8 console shells, characters may be mangled if client encoding is not set to UTF-8.
- **Choice:**
  1. Primary strategy: Use `pg_trgm` with GIN indexing `search_text gin_trgm_ops` as specified in Section 5.
  2. Implement `bn_text.py` search key folding and normalization in Python to ensure identical query folding.
  3. Keep the space-separated Python trigram generator available in `app/utils/bn_text.py` as an additional fallback for environments with restricted extensions.
- **Reason:** Natively verified that `pg_trgm` works cleanly when queries pass UTF-8 strings. The Python fallback is implemented and ready if needed.

---

### 2026-11-22: Local Database Setup Strategy

- **Question:** Docker is not currently available/running in the Windows host environment, but PostgreSQL 18.6 is running as a local service on port 5432.
- **Choice:** Provide `docker-compose.yml` for containerized environments (CI, Linux, macOS, and developers with Docker Desktop), while configuring the default local `.env` to connect to `postgresql://postgres:admin@localhost:5432/pg`.
- **Reason:** Allows immediate, frictionless local development and test execution without blocking on Docker Desktop installation.

---

### 2026-12-03: Relax Family Group Member Relationship Constraint

- **Question:** Must every member added to a `family` group already have an active `family` relationship edge with an existing member (or any family relationship when empty)?
- **Choice:** Relaxed `validate_family_membership` in `app/services/groups.py` so any person can be added to a family group without requiring an existing relative relationship edge. Unique-per-tree constraint (`already_member_in_tree`) remains enforced.
- **Reason:** Owner explicitly requested flexibility to build family groups before all pairwise relationship edges are recorded.
