# Architecture & Design Decisions Log

Format: Date, Question/Topic, Choice, Reason.

---

### 2026-11-22: Bengali Trigram Search Spike & Fallback Strategy (§7.4)

- **Question:** How does `pg_trgm` behave on Bengali text in the local development PostgreSQL environment vs. Linux/Cloud (Neon)?
- **Observation:** Running `SELECT show_trgm('বাংলাদেশ');` on local Windows PostgreSQL 18.6 (database `pg` with collation `English_United States.1252`) produces an empty set `{}` because `pg_trgm`'s default character classification (`isword`) on non-UTF8/non-ICU Windows collations skips non-ASCII Unicode characters.
- **Choice:**
  1. Follow Section 7.4 fallback specification: store an extra column `search_ngrams text` containing space-separated character trigrams generated deterministically in Python from `search_key(text)`.
  2. For full-text search indexing, query with `LIKE '%tri%'` or GIN index over `to_tsvector('simple', search_ngrams)` or `ILIKE` on `search_text`.
  3. When deploying to Linux/Neon with UTF-8 / ICU locale, both `pg_trgm` similarity and Python-generated trigram indexing remain compatible.
- **Reason:** Guarantees 100% reliable Bengali substring and trigram matching in all environments (Windows local development, CI runners, and Linux/Neon cloud databases) without relying on OS-level C-locale quirks.

---

### 2026-11-22: Local Database Setup Strategy

- **Question:** Docker is not currently available/running in the Windows host environment, but PostgreSQL 18.6 is running as a local service on port 5432.
- **Choice:** Provide `docker-compose.yml` for containerized environments (CI, Linux, macOS, and developers with Docker Desktop), while configuring the default local `.env` to connect to `postgresql://postgres:admin@localhost:5432/pg`.
- **Reason:** Allows immediate, frictionless local development and test execution without blocking on Docker Desktop installation.
