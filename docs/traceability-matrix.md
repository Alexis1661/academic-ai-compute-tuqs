# Traceability Matrix & Automated Quality Gate — Module 8 (TUQS, Impl-2)

**Platform:** Academic AI Compute Fabric  
**Subsystem:** Module 8 — Token Usage & Quota Service (TUQS)  
**Lead Architect:** Alexis Delgado · **Test Lead:** Valentina Gómez  
**Skill:** `bmad-testarch-trace`  
**Automated Gate Verdict:** **PASS** for the Impl-2 scope (Stories 8.1–8.6 + OpenAPI v1.2.0 + k6 NFR gate + Playwright forensic traces). PRD NFRs that belong to the wider platform are mapped in §5 with an explicit status (PASS / PARTIAL / DEFERRED); none is left unmapped.  
**Last verification:** 2026-12-07 local (clean virtual environment, `pip install -e ".[dev]"`, ruff 0.11.13, k6 v2.4.0) and GitHub Actions [run 47951478783](https://github.com/Alexis1661/academic-ai-compute-tuqs/actions/runs/47951478783) — all 4 jobs successful.

---

## 1. End-to-End Traceability Architecture

$$\text{PRD Req (FR/NFR) + Invariants (AD-n)} \longrightarrow \text{Annex User Story (8.1–8.6)} \longrightarrow \text{Testing Flow (A–E)} \longrightarrow \text{CI Job / Local Evidence} \longrightarrow \text{Verdict}$$

Lint, Pytest (branch coverage gate `>= 90%`) and Playwright run from the single-command gate runner (`python run_quality_gate.py --e2e`). The k6 NFR gate needs a running service and runs in the `nfr-k6-gate` CI job or manually (see [`evidence/k6-conditions.md`](evidence/k6-conditions.md)). All four stages are defined in [`.github/workflows/ci-quality-gate.yml`](../.github/workflows/ci-quality-gate.yml).

---

## 2. Implemented Functional Requirements & Stories (Module 8: 8.1–8.6)

| PRD Req | Requirement | Story | Mandated Flow | Code Artifact(s) | Automated Test Evidence (paths relative to `tests/` unless noted) | CI Gate Job | Verdict |
|---|---|---|---|---|---|---|---|
| **FR-1** | Token Consumption Event Ingestion | **8.1** | Flow B / C | `src/application/use_cases.py` (`IngestTokenEvent`), `src/adapters/outbound/sql_repository.py` (`record_consumption`) | `unit/test_story_8_1_ledger_ingestion.py` (13), `contract/test_openapi_contract.py` (5) | `lint-and-pytest` | **PASS** |
| **FR-4** | Append-Only Immutable Token Ledger | **8.1** | Flow B / C | `src/domain/models.py`, `migrations/versions/0001_initial_schema.py` | `integration/test_atomic_consumption.py` (2 — 8 threads, counter == ledger sum; rollback on failed ledger insert), `integration/test_migrations.py` (5) | `lint-and-pytest` | **PASS** |
| **FR-11** | Soft-Warning Header at 80% Quota Threshold | **8.2** | Flow B / C | `src/domain/services.py`, `src/adapters/inbound/router.py` (`X-Quota-Warning: 80`) | `unit/test_story_8_2_soft_warning.py` (9), `unit/test_domain_quota_service.py` (18) | `lint-and-pytest` | **PASS** |
| **FR-6, FR-10, FR-12** | Zero-Tolerance Admission & Explained 100% Hard Denial | **8.3** | Flow B / C | `src/domain/services.py`, `src/adapters/inbound/schemas.py`, `src/adapters/inbound/errors.py` | `unit/test_story_8_3_hard_denial.py` (9), `unit/test_error_handling.py` (11), `unit/test_fleet_and_health.py` (3) | `lint-and-pytest` | **PASS** |
| **FR-7** | Atomic Token Reservation / Zero Overdrafts | **8.4** | **Flow A (ATDD-First)** | `src/adapters/outbound/sql_repository.py` (`reserve_tokens`), `src/adapters/inbound/router.py` (`POST /api/v1/quota/reserve`) | `integration/test_story_8_4_atomic_reservation.py` (5 — 20 barrier races on independent connections). Red phase: [`evidence/atdd-red-phase-8-4-replay.txt`](evidence/atdd-red-phase-8-4-replay.txt) (stub → 4 failed; naive read-modify-write → `assert [200, 200] == [200, 429]`; production → 5 passed), reproducible with `scripts/replay_atdd_red_phase.py` | `lint-and-pytest` | **PASS** |
| **FR-15** | High-Throughput Midnight Period Rollover | **8.5** | **Flow D (Quality Gate / NFR)** | `src/application/use_cases.py` (`MidnightResetJob`), `src/adapters/outbound/sql_repository.py` (`bulk_reset_daily_quotas`), `src/adapters/inbound/router.py` (`POST /api/v1/quota/cron/midnight-reset`) | `unit/test_story_8_5_midnight_reset.py` (7), `nfr/quota-batch-reset.js` → [`evidence/k6-run-impl2-final-run1.txt`](evidence/k6-run-impl2-final-run1.txt), [`run2`](evidence/k6-run-impl2-final-run2.txt), JSON summaries and SQL audits (`k6-*-impl2-final-run*`) | `lint-and-pytest` + `nfr-k6-gate` | **PASS** |
| **FR-19** | Real-Time Usage Ledger & Breach Alert Banner | **8.6** | **Flow E (Playwright E2E + POM)** | `src/frontend/templates/quota_dashboard.html`, `src/adapters/inbound/router.py` (`GET /student/quota`) | `unit/test_story_8_6_dashboard.py` (4), `e2e/pages/UsageDashboardPage.ts`, `e2e/quota-breach-alert.spec.ts` (3) → [`evidence/playwright-pass-trace.zip`](evidence/playwright-pass-trace.zip) | `lint-and-pytest` + `playwright-e2e-traces` | **PASS** |

Remaining PRD functional requirements (`FR-2`, `FR-3`, `FR-5`, `FR-8`, `FR-9`, `FR-13`, `FR-14`, `FR-16`–`FR-18`, `FR-20`) are out of the Impl-2 story scope and listed in §6.

---

## 3. Architectural Invariants Verification (`AD-n`)

| Invariant | Design Rule | Enforcement & Proof | Status |
|---|---|---|---|
| **AD-1** | Single atomic transaction per admission/consumption write | Single DB transaction in `SQLQuotaRepository.record_consumption` & `reserve_tokens`; rollback verified on simulated fault (`integration/test_atomic_consumption.py::test_failed_ledger_insert_rolls_back_counter`). | **PASS** |
| **AD-3** | Bounded grants (`used + requested <= limit`) | `CheckAllowance` zero-tolerance check (Story 8.3) + atomic `WHERE tokens_used + :req <= token_limit` conditional `UPDATE` (Story 8.4, 20 concurrent barrier iterations). | **PASS** |
| **AD-4** | Append-only ledger & counter conservation | `token_ledger` append-only table with SQL `CHECK` constraints (`0001_initial_schema.py`), `BIGINT` counters (`0002_bigint_token_counters.py`); midnight rollover inserts new period rows and never updates prior rows (k6 SQL audit: 2,000 prior rows still at 102,000). | **PASS** |
| **AD-5** | Single injectable clock (`IClock`) & period keys | `IClock` read once per use case; `FakeClock` in unit/integration tests eliminates wall-clock flakiness (`tests/fixtures/fake_clock.py`). | **PASS** |
| **AD-6** | Explainable non-ALLOW decisions | Every denial emits `DAILY_QUOTA_EXCEEDED` + human reason + `resets_at` (Story 8.3) or HTTP `429` with `{ remaining_tokens, requested_tokens }` (Story 8.4). | **PASS** |
| **AD-7** | Fail closed on storage faults | `OperationalError` maps to structured `ErrorBody` HTTP `503` + `Retry-After: 5` on reads & writes (`unit/test_error_handling.py`). | **PASS** |
| **AD-8** | Fail-closed admin protection on cron & test seed | `X-Admin-Token` verified with constant-time `hmac.compare_digest` (HTTP `403` when unset/wrong); seed endpoint restricted to `APP_ENV in {test, development}` + `ENABLE_TEST_SEED=true` (`unit/test_story_8_5_midnight_reset.py::test_administration_fails_closed`). | **PASS** |
| **AD-19** | Strictly atomic quota reservation (500 left, two concurrent 400s -> 1x 200, 1x 429, 100 remaining) | Enforced in `SQLQuotaRepository.reserve_tokens`; verified across 20 barrier-synchronized physical connection pairs; the same test detects the naive read-modify-write overdraft (red-phase replay). | **PASS** |

---

## 4. Testing Pyramid & Quality Gate Evidence

| Layer / Requirement | Target | Measured Verification | CI Job | Verdict |
|---|---|---|---|---|
| **Static Lint (`ruff`)** | 0 violations, reproducible on any machine | Rule set pinned in `pyproject.toml` (`[tool.ruff.lint] select = ["E4","E7","E9","F"]`, `ruff>=0.3.0,<0.12`). `ruff check .` -> All checks passed (also passes on ruff 0.17.6 thanks to the explicit rule set) | `lint-and-pytest` | **PASS** |
| **Testing Pyramid & Coverage** | Unit + Integration + Contract + E2E; >= 90% branch coverage | **97 Python tests passed** (80 unit, 12 integration, 5 contract): **93%** `src/` (statements + branches), **98%** `src/domain/`; **3 Playwright E2E passed**. Gate enforced locally and in CI with `--cov-fail-under=90` ([`test-evidence-impl2-final.txt`](test-evidence-impl2-final.txt)) | `lint-and-pytest`, `playwright-e2e-traces` | **PASS** |
| **Story 8.4 ATDD red phase** | Test witnessed failing for the authentic reason before production code | Reproducible replay: stub -> `4 failed, 1 passed`; naive check-then-act -> `assert [200, 200] == [200, 429]` (overdraft); production -> `5 passed` ([`evidence/atdd-red-phase-8-4-replay.txt`](evidence/atdd-red-phase-8-4-replay.txt)). The original chronological red-phase console log was not preserved; the replay is labelled as such. | local (`scripts/replay_atdd_red_phase.py`) | **PASS** |
| **Story 8.5 k6 NFR gate** | 2,000 buckets rolled over in `< 2.0 s` under 50 concurrent readers; 0 read errors; read `p95 < 1,000 ms`, `p99 < 1,500 ms`; `http_req_failed == 0` | k6 v2.4.0, 4 Uvicorn workers, isolated SQLite WAL DB. **Run 1:** reset 42 ms, 4,042 reads, 0 errors, p95 133.44 ms, p99 204.31 ms. **Run 2:** reset 168 ms, 4,468 reads, 0 errors, p95 159.83 ms, p99 197.91 ms. All thresholds passed (k6 exit 0); SQL audit: 2,000 prior rows unchanged + 2,000 current rows at 0 with carried limit 120,000. **CI ([run 47951478783](https://github.com/Alexis1661/academic-ai-compute-tuqs/actions/runs/47951478783)):** reset 78 ms, 13,768 reads, 0 errors, p95 39.46 ms, p99 84.41 ms | `nfr-k6-gate` | **PASS** |
| **Story 8.6 Web E2E + Trace** | Green -> Amber -> Red + breach banner via POM, 0 `waitForTimeout`, `trace.zip` captured | `npx playwright test --trace on` -> **3 passed**; trace archived at [`evidence/playwright-pass-trace.zip`](evidence/playwright-pass-trace.zip); captured on CI in [run 47951478783](https://github.com/Alexis1661/academic-ai-compute-tuqs/actions/runs/47951478783) (3 passed, `trace.zip` uploaded as artifact, copies in `evidence/ci/`) | `playwright-e2e-traces` | **PASS** |
| **Contract Drift Guard** | Running FastAPI app matches `docs/contracts/openapi.yaml` (v1.2.0) | `contract/test_openapi_contract.py` -> **5 passed** (Impl-1 + Impl-2 routes & schemas) | `lint-and-pytest` | **PASS** |

**Latency budget scope.** The k6 read budget (`p95 < 1,000 ms`) applies to balance reads on the SQLite reference environment while the 2,000-row rollover runs; it sits below the 2 s read timeout. PRD `NFR-1` (admission `p95 <= 50 ms` at 100 concurrent requests on PostgreSQL) is a different endpoint and environment and is **not** claimed here (see §5). Earlier November runs (`evidence/k6-run-*.txt` without the `impl2-final` suffix) used the previous `p95 < 50 ms` read threshold and all failed it (k6 exit 99); they are kept unchanged as history.

---

## 5. Non-Functional Requirements Mapping (PRD NFR-1 … NFR-15)

| NFR | Requirement (summary) | Evidence in this delivery | Status |
|---|---|---|---|
| **NFR-1** | Admission p95 <= 50 ms, p99 <= 120 ms at 100 concurrent requests | Not measured: no PostgreSQL reference environment in Impl-2. k6 read budget of §4 is a different metric. | **DEFERRED** |
| **NFR-2** | >= 500 usage events/s for 60 s, zero lost events | Lost-update safety proven (`integration/test_atomic_consumption.py`); sustained throughput not load-tested. | **PARTIAL** |
| **NFR-3** | 1,000 concurrent reservations on one bucket never overdraft, 20 repetitions | 20 repetitions of a 2-way race (`integration/test_story_8_4_atomic_reservation.py`); 1,000-way contention not run. | **PARTIAL** |
| **NFR-4** | Idempotent `event_id` / `request_id` retries | Idempotency keys (`AD-2`) not implemented. | **DEFERRED** |
| **NFR-5** | Counter equals ledger sum per `(bucket, period)` | Verified for the ingestion path (`integration/test_atomic_consumption.py`); reservations are not ledgered until settlement (`FR-8`) exists. | **PARTIAL** |
| **NFR-6** | Resets complete within 5 s of reset time | Reset completes in 42–168 ms once triggered (k6) and is idempotent; the in-process scheduler is external (cron calls the endpoint). | **PARTIAL** |
| **NFR-7** | 80% notification within 2 s | Warning returned synchronously on the crossing response (`X-Quota-Warning`, `unit/test_story_8_2_soft_warning.py`). | **PASS** |
| **NFR-8** | All DENY responses carry FR-10 fields and a `rule_id` | `reason_code`, `reason`, `resets_at` verified (`unit/test_story_8_3_hard_denial.py`); no separate `rule_id` field. | **PARTIAL** |
| **NFR-9** | No secrets in logs; admin endpoints require admin role | Admin token compared in constant time and never logged; fail-closed 403 tested. Institutional RBAC and a log-scan test are not implemented. | **PARTIAL** |
| **NFR-10** | Limit changes and resets produce an audit record (actor, timestamp) | Reset is logged (`midnight_reset_complete`) without actor; no audit table. | **DEFERRED** |
| **NFR-11** | Recovery after interruption; expired reservations released in 60 s | Atomic transactions roll back on failure; reservation TTL (`FR-9`) not implemented. | **DEFERRED** |
| **NFR-12** | Startable on a clean machine without GPU | Clean virtual environment: `pip install -e ".[dev]"`, `python src/main.py`, `uvicorn`, pytest, Playwright all pass; `docker compose config` valid. | **PASS** |
| **NFR-13** | WCAG 2.1 AA on the quota console | `role="alert"` banners, `role="progressbar"` with `aria-valuenow`, numeric text besides colour; no automated accessibility scan. | **PARTIAL** |
| **NFR-14** | 5,000 users, 60 courses, 1,000,000 ledger rows | k6 seeds 2,000 users; the full envelope is not seeded. | **DEFERRED** |
| **NFR-15** | UTC storage; reset times displayed in America/Bogota | UTC storage and UTC period keys; the UI shows resets in UTC (review decision 2026-10-26, `src/domain/models.py`). | **PARTIAL** (documented deviation) |

---

## 6. Deferred Platform Roadmap (Outside Module 8 Impl-2 Scope)

Full platform PRD (`docs/prd.md`) items from Solu-2 planned beyond Module 8's 6 Annex stories are tracked explicitly in `academic-ai-compute-tuqs-bmad/_bmad-output/implementation-artifacts/deferred-work.md`:

- **Multi-bucket & Reservations Lifecycle:** `FR-2`, `FR-3` (GPU-seconds estimation), `FR-5`, `FR-8` (settlement/refund), `FR-9` (reservation TTL expiry), `FR-13`, `FR-14` (`AD-2` idempotency keys, `solu2/` two-phase contracts). Until `FR-8` exists, a reservation and the later consumption event both add to `tokens_used`.
- **Platform Admin & Export:** `FR-16`, `FR-17`, `FR-18`, `FR-20` (institutional RBAC user console & CSV audit exports beyond shared `ADMIN_TOKEN`).
- **NFRs marked DEFERRED or PARTIAL in §5.**

---

## 7. CI/CD Quality Gate Architecture

1. **GitHub Actions CI ([`.github/workflows/ci-quality-gate.yml`](../.github/workflows/ci-quality-gate.yml)):**
   - Job 1 (`lint-and-pytest`): `ruff check .` and `pytest --cov=src --cov-branch --cov-fail-under=90`.
   - Job 2 (`playwright-e2e-traces`): installs Chromium, runs `npx playwright test --trace on`, uploads `trace.zip` + `playwright-report/` (`retention-days: 14`).
   - Job 3 (`nfr-k6-gate`): installs Grafana `k6`, runs Alembic migrations, launches 4-worker Uvicorn on an isolated test DB, runs `k6 run tests/nfr/quota-batch-reset.js`, uploads `ci-k6-summary.json`.
   - Job 4 (`quality-gate-verdict`): runs only when the 3 upstream jobs succeed.
2. **Local Single-Command Runner ([`run_quality_gate.py`](../run_quality_gate.py)):**
   - `python run_quality_gate.py` runs Ruff + Pytest with `--cov-fail-under=90` (same thresholds as CI).
   - `python run_quality_gate.py --e2e` additionally bootstraps `tests/e2e/node_modules` (if absent) and runs Playwright with `--trace on`.
   - k6 is not part of the local runner because it needs a running service; the exact manual procedure is in [`evidence/k6-conditions.md`](evidence/k6-conditions.md).

3. **CI execution evidence (GitHub Actions run [#47951478783](https://github.com/Alexis1661/academic-ai-compute-tuqs/actions/runs/47951478783), [PR #1](https://github.com/Alexis1661/academic-ai-compute-tuqs/pull/1), commit `9470ce1`, 2026-12-08 00:11–00:13 UTC, `ubuntu` runner, Python 3.12.16):**

   | Job | Result | Key output |
   |---|---|---|
   | `lint-and-pytest` | success | ruff 0.11.13 `All checks passed!`; `97 passed`; `Required test coverage of 90% reached. Total coverage: 93.03%` |
   | `playwright-e2e-traces` | success | `3 passed (14.4s)`; artifact `playwright-forensic-traces` with 3 `trace.zip` + HTML report |
   | `nfr-k6-gate` | success | k6 v2.4.0: reset 78 ms, 2,000 rows created; 13,768 reads, 0 errors; read p95 39.46 ms, p99 84.41 ms; `http_req_failed` 0 / 15,770; artifact `k6-nfr-summary` |
   | `quality-gate-verdict` | success | runs only after the three jobs above succeed |

   Copies of the CI artifacts are archived in [`evidence/ci/`](evidence/ci/): `ci-run-47951478783.log` (full job logs), `ci-k6-summary.json`, and the three CI traces (`playwright-ci-trace-breach-banner.zip`, `playwright-ci-trace-green-to-amber.zip`, `playwright-ci-trace-fresh-student.zip`).
