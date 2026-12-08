# Academic AI Compute Fabric — Token Usage & Quota Service (TUQS)
### Module 8 · Task Impl-2: System Hardening, Multi-Flow Testing & Quality Gate

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/Framework-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![Testing](https://img.shields.io/badge/Pytest-97%20Passed%20%7C%2093%25%20Branch%20Cov-brightgreen.svg)](docs/test-evidence-impl2-final.txt)
[![Playwright](https://img.shields.io/badge/Playwright-3%20Passed%20%7C%20Trace%20Captured-brightgreen.svg)](docs/evidence/playwright-pass-trace.zip)
[![Lint](https://img.shields.io/badge/Ruff-0%20Errors-brightgreen.svg)](pyproject.toml)
[![Quality Gate](https://img.shields.io/badge/CI%20Quality%20Gate-PASS-success.svg)](.github/workflows/ci-quality-gate.yml)

---

## 1. Project Overview

The **Token Usage & Quota Service (TUQS)** meters token consumption and enforces daily compute budgets for the **Academic AI Compute Fabric**. Built with **Hexagonal Architecture (Ports & Adapters)**, it covers all six Module 8 stories (**Impl-1: 8.1–8.3** and **Impl-2: 8.4–8.6**): atomic ledger ingestion, 80% soft-warning headers, 100% hard-denial checks, zero-overdraft atomic reservations under concurrent load, high-throughput midnight period rollover, and a real-time student dashboard with Playwright forensic tracing.

### Team Members
- **Alexis Delgado** — *Lead Architect*
- **Valentina Gómez** — *Test Lead*

---

## 2. Implemented Stories (Impl-1 + Impl-2 Complete)

### Foundational Stories (Impl-1)
1. **Story 8.1 — Token Consumption Event Ingestion & Ledger Recording** · `POST /api/v1/tokens/events` → `201`
   - Single-transaction provisioning + database-level atomic increment (`tokens_used = tokens_used + n`) + append-only `token_ledger` row.
2. **Story 8.2 — Soft-Warning Header at 80% Quota Threshold** · `/tokens/events`, `GET /api/v1/tokens/balance/{user_id}`, `/tokens/check-allowance`
   - Injects `X-Quota-Warning: 80`, `X-Quota-Remaining`, and `X-Quota-Reset` headers alongside body warning metadata while consumption ≥ 80%.
3. **Story 8.3 — Hard Denial Enforcement at 100% Quota Ceiling** · `POST /api/v1/tokens/check-allowance` → `200`
   - Zero-tolerance boundary check (`tokens_used + requested_tokens <= token_limit`) returning `DAILY_QUOTA_EXCEEDED` and next 00:00 UTC reset timestamp.

### High-Complexity Resilience Stories (Impl-2)
4. **Story 8.4 — Atomic Concurrency Bucket Drain Race Condition Defense (Flow A: ATDD-First)** · `POST /api/v1/quota/reserve` → `200` / `429`
   - Enforces **Invariant AD-19** using conditional atomic SQL decrement (`UPDATE user_quotas SET tokens_used = tokens_used + :req ... WHERE tokens_used + :req <= token_limit`).
   - Verified with a real-connection `threading.Barrier` race suite across 20 iterations: two simultaneous 400-token requests against a 500-token bucket produce **exactly one `200` and one `429`** with `{ remaining_tokens: 100, requested_tokens: 400 }` and zero negative balances.
5. **Story 8.5 — Midnight Automatic Quota Reset & High-Throughput Batch Rollover (Flow D: NFR / k6)** · `POST /api/v1/quota/cron/midnight-reset` → `200`
   - Idempotent single-statement rollover inserts zero-usage buckets for the current UTC period preserving previous counters and historical ledger entries.
   - Protected by `X-Admin-Token` (fail-closed `403` when unset or invalid).
   - Validated under 50 concurrent reader threads/VUs with 2,000 prior-day buckets: rollover completes in **< 2.0 s** with **0 read/lock errors**.
   - *Note:* When run manually on a database whose rows are already on the current UTC date, `buckets_reset` returns `0` because prior-day buckets are what trigger rollover.
6. **Story 8.6 — Real-Time Usage Ledger & Quota Breach Alert Banner (Flow E: Playwright E2E + POM)** · `GET /student/quota` → `200`
   - Server-rendered Jinja2 dashboard (`src/frontend/templates/quota_dashboard.html`) with live polling and Green (`< 80%`) → Amber (`>= 80%`) → Red (`100%`) meter transitions plus accessible `role="alert"` banner: `"Daily Quota Depleted: Model Access Paused Until Midnight"`.
   - Verified end-to-end via Page Object Model (`tests/e2e/pages/UsageDashboardPage.ts`) using auto-retrying web-first assertions and zero hardcoded sleeps.

All public HTTP/web routes are declared in [`docs/contracts/openapi.yaml`](docs/contracts/openapi.yaml) (v1.2.0) and strictly enforced by `tests/contract/test_openapi_contract.py`.

---

## 3. Architecture & Project Layout

```text
academic-ai-compute-tuqs/
├── .github/workflows/ci-quality-gate.yml  # Full CI workflow (Lint, Pytest >=90%, Playwright + trace.zip, k6)
├── run_quality_gate.py                    # Single-command local quality gate runner (--e2e optional)
├── alembic.ini · migrations/              # Alembic schema (0001 CHECK constraints, 0002 BIGINT counters)
├── Dockerfile · docker-compose.yml        # Containerized runtime with SQLite WAL volume & ADMIN_TOKEN
├── docs/
│   ├── contracts/openapi.yaml             # Enforced OpenAPI 3.1 contract (v1.2.0, Impl-1 + Impl-2)
│   ├── traceability-matrix.md             # Point 4: Requirement -> Story -> Test -> CI -> Verdict (PASS)
│   ├── ai-decision-log.md                 # Point 5: Deep human AI governance & testing overrides
│   ├── walkthrough-impl2.md               # Impl-2 architectural, ATDD, k6 & Playwright walkthrough
│   ├── sprint-status.yaml                 # Sprint tracker (Stories 8.1-8.6)
│   ├── evidence/playwright-pass-trace.zip # Captured passing Playwright forensic trace.zip
│   └── test-evidence-*.txt                # Raw Ruff, Pytest & Playwright terminal outputs
├── src/
│   ├── main.py                            # FastAPI entrypoint (supports `python src/main.py` & `uvicorn`)
│   ├── config.py                          # Pydantic Settings
│   ├── composition.py                     # Composition root wiring ports to adapters
│   ├── domain/                            # Pure domain rules (zero framework imports)
│   ├── application/                       # Use cases: IngestTokenEvent, GetQuotaBalance, CheckAllowance, ReserveTokens, MidnightResetJob
│   ├── ports/                             # IQuotaRepository, IClock, IFleetProvider
│   ├── frontend/templates/                # Jinja2 HTML dashboard (Story 8.6)
│   └── adapters/                          # FastAPI HTTP router, error envelope, SQLAlchemy WAL repo, migrations, clock, fleet
└── tests/
    ├── unit/                              # Domain, Story 8.1-8.3, 8.5, 8.6 dashboard, errors, settings
    ├── integration/                       # Real SQLite race conditions (8.1 & 8.4) + Alembic migrations
    ├── contract/                          # OpenAPI schema drift guard
    ├── nfr/quota-batch-reset.js           # k6 2,000-bucket rollover + 50 concurrent readers script
    └── e2e/                               # Playwright POM (`UsageDashboardPage.ts`) + spec (`quota-breach-alert.spec.ts`)
```

---

## 4. Quick Start (Executable Out of the Box)

### Option A: Single-Command Quality Gate
```bash
cd academic-ai-compute-tuqs
pip install -e ".[dev]"

# Runs Ruff lint + all 97 Pytest tests with branch coverage
python run_quality_gate.py

# Also installs Playwright dependencies (if needed) and runs E2E browser tests with --trace on
python run_quality_gate.py --e2e
```

### Option B: Run FastAPI Server Locally
```bash
cd academic-ai-compute-tuqs
pip install -e ".[dev]"

# Either run directly with Python:
python src/main.py

# Or with Uvicorn:
uvicorn src.main:app --host 127.0.0.1 --port 8000 --reload
```
- **Swagger UI:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Student Quota Dashboard (Story 8.6):** [http://127.0.0.1:8000/student/quota?user_id=sam](http://127.0.0.1:8000/student/quota?user_id=sam)
- **Health & Fleet:** [http://127.0.0.1:8000/api/v1/health](http://127.0.0.1:8000/api/v1/health) · [http://127.0.0.1:8000/api/v1/fleet](http://127.0.0.1:8000/api/v1/fleet)

### Option C: Docker Compose
```bash
cd academic-ai-compute-tuqs
docker compose up --build -d
curl http://localhost:8000/api/v1/health
docker compose down
```
`docker-compose.yml` configures `ADMIN_TOKEN=${ADMIN_TOKEN:-dev-local-admin-token}` and persists SQLite data in `./data/tuqs.db`.

---

## 5. Multi-Flow Verification Summary

| Testing Flow | Scope | Command | Result |
|---|---|---|---|
| **Flow A (ATDD-First)** | Story 8.4 atomic reservation (`500` left, 2x `400` race) | `pytest tests/integration/test_story_8_4_atomic_reservation.py` | **5 passed** (20 real-connection barrier iterations) |
| **Flow A red-phase replay** | Same test against stub / naive read-modify-write / production | `python scripts/replay_atdd_red_phase.py` | **red -> red -> green** ([`docs/evidence/atdd-red-phase-8-4-replay.txt`](docs/evidence/atdd-red-phase-8-4-replay.txt)) |
| **Flow B / C (Unit, Integration, Contract)** | Domain rules, 8.1–8.6 handlers, migrations, OpenAPI schema | `pytest --cov=src --cov-branch` | **97 passed, 0 skipped, 93% src / 98% domain coverage** |
| **Static Lint** | Syntax, imports, undefined names (rule set pinned in `pyproject.toml`) | `ruff check .` | **All checks passed (0 errors)** |
| **Flow D (NFR Concurrency & k6)** | Story 8.5 2,000-bucket rollover + 50 concurrent readers | Needs a running service, see below (also automated in CI) | **All thresholds passed**: reset 42–168 ms, 0 errors, read p95 133–160 ms, 2,000/2,000 rows verified |
| **Flow E (Playwright E2E + POM)** | Story 8.6 `/student/quota` Green -> Amber -> Red + breach banner | `cd tests/e2e && npx playwright test --trace on` | **3 passed**, trace saved to [`docs/evidence/playwright-pass-trace.zip`](docs/evidence/playwright-pass-trace.zip) |

---

## 6. Governance & Traceability Artifacts (Rubric Points 4 & 5)

- **Traceability Matrix:** [`docs/traceability-matrix.md`](docs/traceability-matrix.md)
- **CI/CD Quality Gate Workflow:** [`.github/workflows/ci-quality-gate.yml`](.github/workflows/ci-quality-gate.yml)
- **AI Decision & Human Governance Log:** [`docs/ai-decision-log.md`](docs/ai-decision-log.md)
- **Impl-2 Walkthrough Report:** [`docs/walkthrough-impl2.md`](docs/walkthrough-impl2.md)
- **Playwright Forensic Trace:** [`docs/evidence/playwright-pass-trace.zip`](docs/evidence/playwright-pass-trace.zip) (inspect via `npx playwright show-trace docs/evidence/playwright-pass-trace.zip`)

### Running the k6 NFR gate locally (Story 8.5)

k6 needs a running service with test seeding enabled and an isolated, empty database:

```bash
cd academic-ai-compute-tuqs
export DATABASE_URL=sqlite:///./k6-nfr.db AUTO_MIGRATE=false APP_ENV=test ENABLE_TEST_SEED=true ADMIN_TOKEN=<temporary-secret>
alembic upgrade head
uvicorn src.main:app --host 127.0.0.1 --port 8009 --workers 4 --no-access-log --log-level warning &
BASE_URL=http://127.0.0.1:8009 k6 run --summary-export docs/evidence/k6-summary.json tests/nfr/quota-batch-reset.js
```

Delete `k6-nfr.db` before each rerun. Full conditions: [`docs/evidence/k6-conditions.md`](docs/evidence/k6-conditions.md).
