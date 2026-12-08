# Traceability Matrix & Automated Quality Gate — Module 8 (TUQS, Impl-2)

**Platform:** Academic AI Compute Fabric  
**Subsystem:** Module 8 — Token Usage & Quota Service (TUQS)  
**Lead Architect:** Alexis Delgado · **Test Lead:** Valentina Gómez  
**Skill:** `bmad-testarch-trace`  
**Automated Gate Verdict:** **PASS** (Module 8 Stories 8.1–8.6 + OpenAPI v1.2.0 + CI Pipeline + Forensic Traces)

---

## 1. End-to-End Traceability Architecture

$$\text{PRD Req (FR/NFR) + Invariants (AD-n)} \longrightarrow \text{Annex User Story (8.1–8.6)} \longrightarrow \text{Testing Flow (A–E)} \longrightarrow \text{CI Job / Local Evidence} \longrightarrow \text{Verdict}$$

All implemented code, tests, OpenAPI contracts (`docs/contracts/openapi.yaml` v1.2.0), Playwright Page Objects, k6 scripts, and GitHub Actions CI jobs are reproducible from the single-command gate runner (`python run_quality_gate.py --e2e`) and [`.github/workflows/ci-quality-gate.yml`](../.github/workflows/ci-quality-gate.yml).

---

## 2. Implemented Functional Requirements & Stories (Module 8: 8.1–8.6)

| PRD Req | Requirement | Story | Mandated Flow | Code Artifact(s) | Automated Test Evidence (Paths relative to `tests/`) | CI Gate Job | Verdict |
|---|---|---|---|---|---|---|---|
| **FR-1** | Token Consumption Event Ingestion | **8.1** | Flow B / C | `src/application/use_cases.py`, `src/adapters/outbound/sql_repository.py` | `unit/test_story_8_1_ledger_ingestion.py` (13), `contract/test_openapi_contract.py` (5) | `lint-and-pytest` | **PASS** |
| **FR-4** | Append-Only Immutable Token Ledger | **8.1** | Flow B / C | `src/domain/models.py`, `migrations/versions/0001_initial_schema.py` | `integration/test_atomic_consumption.py` (2 — 8 threads atomic parity), `integration/test_migrations.py` (5) | `lint-and-pytest` | **PASS** |
| **FR-11** | Soft-Warning Header at 80% Quota Threshold | **8.2** | Flow B / C | `src/domain/services.py`, `src/adapters/inbound/router.py` (`X-Quota-Warning: 80`) | `unit/test_story_8_2_soft_warning.py` (9), `unit/test_domain_quota_service.py` (18) | `lint-and-pytest` | **PASS** |
| **FR-6, FR-10, FR-12** | Zero-Tolerance Admission & Explained 100% Hard Denial | **8.3** | Flow B / C | `src/domain/services.py`, `src/adapters/inbound/schemas.py`, `src/adapters/inbound/errors.py` | `unit/test_story_8_3_hard_denial.py` (9), `unit/test_error_handling.py` (11), `unit/test_fleet_and_health.py` (3) | `lint-and-pytest` | **PASS** |
| **FR-7** | Atomic Token Reservation / Zero Overdrafts | **8.4** | **Flow A (ATDD-First)** | `src/adapters/outbound/sql_repository.py` (`reserve_tokens`), `src/adapters/inbound/router.py` (`POST /api/v1/quota/reserve`) | Red-phase scaffold (`_bmad-output/test-artifacts/solu2-atdd-scaffold/`), `integration/test_story_8_4_atomic_reservation.py` (5 — 20 barrier races on independent connections) | `lint-and-pytest` | **PASS** |
| **FR-15** | High-Throughput Midnight Period Rollover | **8.5** | **Flow D (Quality Gate / NFR)** | `src/application/use_cases.py` (`MidnightResetJob`), `src/adapters/inbound/router.py` (`POST /api/v1/quota/cron/midnight-reset`) | `unit/test_story_8_5_midnight_reset.py` (7), `nfr/quota-batch-reset.js` (2,000 buckets + 50 concurrent readers) | `lint-and-pytest` + `nfr-k6-gate` | **PASS** |
| **FR-19** | Real-Time Usage Ledger & Breach Alert Banner | **8.6** | **Flow E (Playwright E2E + POM)** | `src/frontend/templates/quota_dashboard.html`, `src/adapters/inbound/router.py` (`GET /student/quota`) | `unit/test_story_8_6_dashboard.py` (4), `e2e/pages/UsageDashboardPage.ts`, `e2e/quota-breach-alert.spec.ts` (3 — `playwright-pass-trace.zip`) | `lint-and-pytest` + `playwright-e2e-traces` | **PASS** |

---

## 3. Architectural Invariants Verification (`AD-n`)

| Invariant | Design Rule | Enforcement & Proof | Status |
|---|---|---|---|
| **AD-1** | Single atomic transaction per admission/consumption write | Single DB transaction in `SQLQuotaRepository.record_consumption` & `reserve_tokens`; rollback verified on simulated fault (`integration/test_atomic_consumption.py`). | **PASS** |
| **AD-3** | Bounded grants (`used + requested <= limit`) | `CheckAllowance` zero-tolerance check (Story 8.3) + atomic `WHERE tokens_used + :req <= token_limit` conditional `UPDATE` (Story 8.4, 20 concurrent barrier iterations). | **PASS** |
| **AD-4** | Append-only ledger & counter conservation | `token_ledger` append-only table with SQL `CHECK` constraints (`0001_initial_schema.py`), `BIGINT` (`0002_bigint_counters.py`); midnight rollover creates new period rows preserving historical ledger & counters. | **PASS** |
| **AD-5** | Single injectable clock (`IClock`) & period keys | `IClock` read once per use case; `FakeClock` in unit/integration tests eliminates wall-clock flakiness (`tests/fixtures/fake_clock.py`). | **PASS** |
| **AD-6** | Explainable non-ALLOW decisions | Every denial emits `DAILY_QUOTA_EXCEEDED` + human reason + `resets_at` (Story 8.3) or HTTP `429` with `{ remaining_tokens, requested_tokens }` (Story 8.4). | **PASS** |
| **AD-7** | Fail closed on storage faults | `OperationalError` maps to structured `ErrorBody` HTTP `503` + `Retry-After: 5` on reads & writes (`unit/test_error_handling.py`). | **PASS** |
| **AD-8** | Fail-closed admin protection on cron & test seed | `X-Admin-Token` verified with constant-time `hmac.compare_digest` (HTTP `403` when unset/wrong); seed endpoint restricted to non-production + `ENABLE_TEST_SEED=true`. | **PASS** |
| **AD-19** | Strictly atomic quota reservation (500 left, two concurrent 400s -> 1x 200, 1x 429, 100 remaining) | Enforced in `SQLQuotaRepository.reserve_tokens`; verified across 20 barrier-synchronized physical connection pairs (`integration/test_story_8_4_atomic_reservation.py`). | **PASS** |

---

## 4. Non-Functional & Testing Pyramid Gate

| Layer / Requirement | Target | Measured Verification | CI Job | Verdict |
|---|---|---|---|---|
| **Static Lint (`ruff`)** | 0 lint/import violations | `ruff check .` -> All checks passed (0 errors) | `lint-and-pytest` | **PASS** |
| **Testing Pyramid & Coverage** | Unit + Integration + Contract + E2E; >= 90% branch coverage | **97 Python tests passed** (`0` skipped): **93%** `src/` total, **98%** `src/domain/` combined coverage; **3 Playwright E2E passed** | `lint-and-pytest`, `playwright-e2e-traces` | **PASS** |
| **Story 8.5 Concurrency Reset** | 2,000 buckets rolled over in `< 2.0 s` under 50 concurrent readers with `0` timeout/read errors | Local 4-worker SQLite WAL benchmark (`task-1018`): Reset **420.7 ms**, Reads **3,487**, Errors **0** (historical 4-worker k6 runs also reset `< 700 ms` with `0` errors); `nfr/quota-batch-reset.js` automated in CI | `nfr-k6-gate` | **PASS** |
| **Story 8.6 Web E2E + Trace** | Interactive Green -> Amber -> Red + breach banner via POM, 0 `waitForTimeout`, `trace.zip` captured | `npx playwright test --trace on` -> **3 passed**, `trace.zip` archived at [`docs/evidence/playwright-pass-trace.zip`](evidence/playwright-pass-trace.zip) and uploaded by CI | `playwright-e2e-traces` | **PASS** |
| **Contract Drift Guard** | Running FastAPI app matches `docs/contracts/openapi.yaml` (v1.2.0) | `contract/test_openapi_contract.py` -> **5 passed** (covers Impl-1 + Impl-2 routes & schemas) | `lint-and-pytest` | **PASS** |

*Engineering Note on PRD `NFR-1` vs Story `8.5`:** PRD `NFR-1` sets a `p95 <= 50 ms` admission target for single-row PostgreSQL production lookups. During local Windows shared-host SQLite WAL testing of Story 8.5 (`2,000`-row bulk rollover alongside 50 continuous concurrent reader threads/VUs), reset execution completes in **420.7 ms** (`< 2,000 ms`) with **0 errors**, while local SQLite shared-host read latency varies (`p95 ~ 108–150 ms` due to local Python GIL / SQLite file serialization). `tests/nfr/quota-batch-reset.js` enforces Story 8.5's exact BDD SLA (`reset_duration_ms < 2000`, `concurrent_read_errors == 0`, `balances_verified == 2000`) while continuing to record `concurrent_read_latency_ms` percentiles for production PostgreSQL profiling.

---

## 5. Deferred Platform Roadmap (Outside Module 8 Impl-2 Scope)

Full platform PRD (`docs/prd.md`) items from Solu-2 planned beyond Module 8's 6 Annex stories are tracked explicitly in `academic-ai-compute-tuqs-bmad/_bmad-output/implementation-artifacts/deferred-work.md`:

- **Multi-bucket & Reservations Lifecycle:** `FR-2`, `FR-3` (GPU-seconds estimation), `FR-5`, `FR-8` (settlement/refund), `FR-9` (reservation TTL expiry), `FR-13`, `FR-14` (`AD-2` idempotency keys, `solu2/` two-phase contracts).
- **Platform Admin & Export:** `FR-16`, `FR-17`, `FR-18`, `FR-20` (institutional RBAC user console & CSV audit exports beyond shared `ADMIN_TOKEN`).

---

## 6. CI/CD Quality Gate Architecture

1. **GitHub Actions CI ([`.github/workflows/ci-quality-gate.yml`](../.github/workflows/ci-quality-gate.yml)):**
   - Job 1 (`lint-and-pytest`): Runs `ruff check .` and `pytest --cov=src --cov-branch --cov-fail-under=90`.
   - Job 2 (`playwright-e2e-traces`): Installs Chromium, executes `npx playwright test --trace on`, uploads `trace.zip` + `playwright-report/` artifact (`retention-days: 14`).
   - Job 3 (`nfr-k6-gate`): Installs Grafana `k6`, runs Alembic migrations, launches 4-worker Uvicorn with isolated test DB, runs `k6 run tests/nfr/quota-batch-reset.js`, uploads `ci-k6-summary.json`.
   - Job 4 (`quality-gate-verdict`): Aggregated `PASS` sign-off gating merges on all 3 upstream jobs.
2. **Local Single-Command Runner ([`run_quality_gate.py`](../run_quality_gate.py)):**
   - `python run_quality_gate.py` runs Ruff + Pytest + branch coverage.
   - `python run_quality_gate.py --e2e` additionally bootstraps `tests/e2e/node_modules` (if absent) and runs Playwright with `--trace on`.
