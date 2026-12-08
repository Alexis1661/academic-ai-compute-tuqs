# AI Governance & Implementation Decision Log (Impl-1 & Impl-2)

**Module:** Module 8 — Token Usage & Quota Service (TUQS)  
**Parent Platform:** Academic AI Compute Management Platform (University AI Compute Fabric)  
**Engineering Leads:** Alexis Delgado (Lead Architect) & Valentina Gómez (Test Lead)  
**Standard:** BMad Full Ceremony AI Governance Level 3

Invariant references (`AD-n`) follow `ARCHITECTURE.md`: `AD-1` one atomic transaction per admission/write, `AD-3` bounded counters, `AD-4` append-only ledger reconciled to counters, `AD-5` injectable `IClock` and UTC period keys, `AD-6` explainable denials, `AD-7` fail-closed storage handling, `AD-8` authorized admin boundaries, `AD-19` zero-overdraft atomic reservations.

---

## 1. Impl-1 Governance Decisions Summary (D-01 – D-11)

| # | Step / Story | Persona / Agent | Human Owner | Decision | Summary & Invariant Upheld |
|---|---|---|---|---|---|
| **D-01** | Scaffolding | Amelia (`bmad-agent-dev`) | Alexis Delgado | **REJECT & OVERRIDE** | Rejected raw SQLite cursors inside routers; enforced Ports & Adapters (`src/domain`, `src/ports`, `src/adapters`). |
| **D-02** | Story 8.1 | Amelia (`bmad-agent-dev`) | Valentina Gómez | **MODIFY** *(superseded by D-07)* | Rejected separate read/write steps lacking a unified transaction. |
| **D-03** | Story 8.1 | Amelia (`bmad-agent-dev`) | Alexis Delgado | **ACCEPT** | Adopted Pydantic v2 `TokenEventRequest` non-negative integer constraints (`ge=0`). |
| **D-04** | Story 8.2 | Amelia (`bmad-agent-dev`) | Valentina Gómez | **REJECT & OVERRIDE** | AI omitted HTTP soft-warning header; mandated `X-Quota-Warning: 80`, `X-Quota-Remaining`, `X-Quota-Reset` across quota endpoints (FR-11). |
| **D-05** | Story 8.3 | Amelia (`bmad-agent-dev`) | Alexis Delgado | **MODIFY** | Changed HTTP 403 empty rejection to explained HTTP 200 `{ allowed: false, reason_code: "DAILY_QUOTA_EXCEEDED", resets_at }` (AD-6). |
| **D-06** | Test Setup | Murat (`bmad-tea`) | Valentina Gómez | **ACCEPT** | Adopted deterministic in-memory SQLite + `dependency_overrides[get_db]`. |
| **D-07** | Story 8.1 Review | Claude (`bmad-code-review`) | Alexis Delgado | **REJECT & REWRITE** | Concurrency probe found lost updates; moved increment into atomic SQL `UPDATE ... RETURNING` + single-tx ledger append (`AD-1`, `AD-4`). |
| **D-08** | Contracts | Claude (`bmad-code-review`) | Alexis Delgado | **REJECT & REWRITE** | Replaced unimplemented draft endpoints with an enforced `openapi.yaml` contract (`tests/contract/test_openapi_contract.py`). |
| **D-09** | Error Envelope | Claude (`bmad-code-review`) | Alexis Delgado | **MODIFY** | Unified all error handlers into `ErrorBody` with sanitized `X-Correlation-ID` (`src/adapters/inbound/errors.py`). |
| **D-10** | Architecture | Claude (`bmad-code-review`) | Alexis Delgado | **MODIFY** | Extracted `src/application/`, single composition root (`src/composition.py`), injectable `IClock` + `FakeClock`, and Alembic migrations. |
| **D-11** | Stories 8.1–8.3 | `bmad-code-review` | Alexis Delgado | **DECIDE & PATCH** | Enforced required `subject_id`, `BIGINT` counters (migration `0002`), and fail-closed `503` reads; reached 81 passing tests, 0 lint errors. |

---

## 2. Impl-2 Governance & Human Testing Oversight Log (D-12 – D-23)

| # | Phase / Story | Agent / Reviewer | Human Owner | Decision | Summary of Oversight / Testing Correction |
|---|---|---|---|---|---|
| **D-12** | **Story 8.4** (Flow A: ATDD) | Murat / Amelia | Valentina Gómez | **REJECT & OVERRIDE** *(Critical Test Correction #1)* | AI used `StaticPool` single-connection SQLite for the barrier concurrency test, masking true connection contention. Overridden to migrated file-backed SQLite checking out distinct DBAPI connections across 20 barrier iterations. |
| **D-13** | **Story 8.5** (Flow D: Reset) | Amelia | Alexis Delgado | **REJECT & REWRITE** | AI mutated existing rows (`UPDATE user_quotas SET tokens_used = 0`), erasing active-day audit history tied to `token_ledger` (violating `AD-4`). Replaced with idempotent UTC period rollover (`INSERT ... SELECT ... ON CONFLICT DO NOTHING`, `bulk_reset_daily_quotas`). |
| **D-14** | **Story 8.5** (Security) | Amelia | Alexis Delgado | **REJECT & OVERRIDE** | AI left `/quota/cron/midnight-reset` and `/quota/cron/seed-test-buckets` unauthenticated and enabled in production. Overridden to fail-closed `X-Admin-Token` check (`403` when unset) and `ENABLE_TEST_SEED` gated to non-production. |
| **D-15** | **Story 8.6** (Flow E: Playwright) | Amelia / TEA | Valentina Gómez | **REJECT & OVERRIDE** *(Critical Test Correction #2)* | Rejected AI draft using fixed `waitForTimeout(2000)` / CSS snapshot race reads. Enforced POM (`UsageDashboardPage.ts`), `waitForFunction` state waiters, and web-first auto-retrying `toHaveCSS` assertions (zero sleeps). |
| **D-16** | **Contracts & Coverage** | Implementation Audit | Alexis Delgado | **REJECT & FIX** *(Critical Test & Contract Correction #3)* | Caught that AI marked Impl-2 routes `include_in_schema=False` (hiding Stories 8.4–8.6 from Swagger `/docs` and OpenAPI contract enforcement) and wrote zero unit tests for `/student/quota`. Exposed all Impl-2 routes in OpenAPI `v1.2.0` and added `test_story_8_6_dashboard.py`. |
| **D-17** | **Story 8.5 Concurrency** | Implementation Audit | Alexis Delgado | **EXPERIMENT & REVERT** | AI proposed raising AnyIO threadpool limiter to `total_tokens = 100` alongside SQLite WAL + pool size 25. Benchmark proved `total_tokens = 100` caused SQLite writer starvation (`3,707 ms` reset, `14` HTTP errors). **Reverted** AnyIO limiter change while keeping SQLite WAL (`PRAGMA journal_mode=WAL`), restoring `420.7 ms` reset and `0` errors (httpx benchmark; raw output not preserved, superseded by the k6 evidence of D-22). |
| **D-18** | **Story 8.5 NFR Thresholds** | Test Architect Audit | Valentina Gómez | **MODIFY** *(threshold scope; later corrected by D-22)* | Separated Story 8.5's BDD SLA (`reset < 2.0 s`, `0` read/lock timeouts across 2,000 rows & 50 readers) from PRD `NFR-1`'s PostgreSQL `< 50 ms` admission target. This removed every read-latency threshold, leaving the k6 gate without a p95 budget; D-22 restores one. |
| **D-19** | **Execution & Portability** | Engineering Hardening | Alexis Delgado | **FIX & HARDEN** | Fixed `python src/main.py` sys.path injection, removed unused `QuotaExceededError` lint error in `errors.py`, fixed cross-platform `playwright.config.ts` (`python` vs `python3`), packaged `src/` in `Dockerfile`, and added `ADMIN_TOKEN` defaults in `docker-compose.yml`. |
| **D-20** | **CI/CD & Traceability** | Governance Sign-Off | Alexis Delgado & Valentina Gómez | **APPROVE & SIGN OFF** | Authored `.github/workflows/ci-quality-gate.yml` (Lint, Pytest >=90%, Playwright `--trace on` artifact upload, k6 NFR) and `run_quality_gate.py`, captured clean `playwright-pass-trace.zip`, synced BMad artifacts, and certified **PASS**. Re-opened by the D-21 – D-23 audit. |
| **D-21** | **Lint reproducibility (CI/CD)** | Claude (independent delivery audit, 2026-12-07) | Alexis Delgado | **ACCEPT & FIX** | Audit on a clean environment found `ruff check .` failing with 103 findings: `ruff>=0.3.0` was unpinned and no rule set was declared, so the latest ruff enabled extra default rules. The local gate and the CI `lint-and-pytest` job (which gates all others) would fail. Fixed with `[tool.ruff.lint] select = ["E4","E7","E9","F"]` and `ruff>=0.3.0,<0.12`; local runner now also enforces `--cov-fail-under=90` like CI. |
| **D-22** | **Story 8.5 k6 gate** | Claude (independent delivery audit, 2026-12-07) | Alexis Delgado | **ACCEPT & FIX** *(Critical Test Correction #4)* | All delivered k6 logs showed `thresholds ... have been crossed` while the matrix said PASS, the script had no latency threshold, and the teardown passed vacuously (an absent row returns the default limit with 0 tokens). Restored a read budget (`p95 < 1,000 ms`, `p99 < 1,500 ms`, `http_req_failed == 0`), seeded a non-default limit (120,000) so teardown proves the rows exist, and re-ran k6 twice (exit 0). |
| **D-23** | **Story 8.4 ATDD red phase** | Claude (independent delivery audit, 2026-12-07) | Alexis Delgado | **ACCEPT & FIX** | The cited red-phase baseline (`1 passed, 7 skipped`) contained no failing test. Added `scripts/replay_atdd_red_phase.py`, a reproducible replay labelled as retroactive: stub -> 4 failed; naive read-modify-write -> overdraft caught (`[200, 200] != [200, 429]`); production -> 5 passed. |

---

## 3. Detailed Decision Records (Impl-2)

### Entry D-12: Rejecting Single-Connection `StaticPool` Mocking in Story 8.4 Concurrency Race *(Critical Test Correction #1)*
- **Phase / Story:** Story 8.4 — Flow A (ATDD-First, `AD-19`)
- **Persona / Agent:** Murat (`bmad-tea`) / Amelia (`bmad-agent-dev`)
- **Prompt (Summary):** *"Implement an atomic reservation endpoint (`POST /api/v1/quota/reserve`) and verify with a concurrent barrier test that two simultaneous 400-token requests against a 500-token balance yield one HTTP 200 and one HTTP 429."*
- **AI Output (Summary):** Initial concurrency test reused Pytest's shared in-memory `StaticPool` session across threads, creating a **"Mocking Mirage"** where two threads shared one serialized Python DBAPI connection rather than racing real independent database sessions. Meanwhile, the pre-implementation Solu-2 ATDD scaffold already lived in `academic-ai-compute-tuqs-bmad/_bmad-output/test-artifacts/solu2-atdd-scaffold/test/atdd/tuqs_contracts_test.py` raising `NotImplementedError` in the Red phase.
- **Human Decision:** **REJECT & OVERRIDE** (Decided by **Valentina Gómez**)
- **Technical Rationale:** Testing concurrent lock behavior on a shared single connection proves nothing about database isolation or multi-session race integrity. Under `test_bdd_scenario_atomic_adjudication_prevents_overdraft`, each concurrent thread must check out an independent SQLite file-backed connection, synchronize via `threading.Barrier(2)`, assert distinct `id(driver_connection)` handles (`40` unique handles over `20` race pairs), and hit the atomic SQL `UPDATE user_quotas SET tokens_used = tokens_used + :req WHERE ... tokens_used + :req <= token_limit`.
- **Artifacts Changed:** `tests/integration/test_story_8_4_atomic_reservation.py`, `src/adapters/outbound/sql_repository.py`.

---

### Entry D-13: Overriding Destructive Midnight Wipe with Idempotent UTC Period Rollover
- **Phase / Story:** Story 8.5 — Flow D (Midnight Automatic Quota Reset)
- **Persona / Agent:** Amelia (`bmad-agent-dev`)
- **Prompt (Summary):** *"Implement `POST /api/v1/quota/cron/midnight-reset` to reset 2,000 student daily quotas in under 2 seconds."*
- **AI Output (Summary):** Executed `UPDATE user_quotas SET tokens_used = 0`, wiping the active day's consumption counters in place.
- **Human Decision:** **REJECT & REWRITE** (Decided by **Alexis Delgado**)
- **Technical Rationale:** Mutating historical or current-day rows violates **AD-4** (the ledger sum would no longer reconcile with `user_quotas.tokens_used`) and risks erasing active current-day student usage if invoked slightly after 00:00 UTC. Overrode with a single-statement idempotent rollover (`INSERT INTO user_quotas (user_id, date, tokens_used, token_limit) SELECT ... ON CONFLICT DO NOTHING`, one transaction) for the current UTC date while carrying forward each user's most recent `token_limit`.
- **Artifacts Changed:** `src/adapters/outbound/sql_repository.py` (`bulk_reset_daily_quotas`), `src/application/use_cases.py` (`MidnightResetJob`), `tests/unit/test_story_8_5_midnight_reset.py`.

---

### Entry D-14: Enforcing Fail-Closed Admin Security on Cron and Test Seed Endpoints
- **Phase / Story:** Story 8.5 — Security & Operations Boundary (`AD-8`)
- **Persona / Agent:** Amelia (`bmad-agent-dev`)
- **Prompt (Summary):** *"Expose endpoints to seed 2,000 test buckets and trigger midnight reset for the NFR benchmark."*
- **AI Output (Summary):** Left `POST /api/v1/quota/cron/midnight-reset` and `POST /api/v1/quota/cron/seed-test-buckets` publicly callable without authentication.
- **Human Decision:** **REJECT & OVERRIDE** (Decided by **Alexis Delgado**)
- **Technical Rationale:** Any unauthenticated student could trigger bulk DB writes or pollute quota tables in production. Added `require_admin` dependency validating `X-Admin-Token` via `hmac.compare_digest` (failing closed with HTTP `403` when `ADMIN_TOKEN` is unset) and `require_test_seed` returning HTTP `404` unless `ENABLE_TEST_SEED=true` and `APP_ENV in {"test", "development"}`. Verified by `test_administration_fails_closed`.
- **Artifacts Changed:** `src/adapters/inbound/router.py`, `src/config.py`, `docker-compose.yml`, `.env.example`.

---

### Entry D-15: Replacing Fixed Sleeps and Brittle Color Reads with Web-First POM Assertions *(Critical Test Correction #2)*
- **Phase / Story:** Story 8.6 — Flow E (Playwright E2E + Page Object Model)
- **Persona / Agent:** Amelia / TEA
- **Prompt (Summary):** *"Create the `/student/quota` dashboard and Playwright E2E test verifying Green -> Amber -> Red transitions and the 100% breach banner."*
- **AI Output (Summary):** Earlier browser verification attempted fixed polling timeouts and read raw CSS colors immediately after background API seeding while CSS transitions were mid-animation, causing flaky failures.
- **Human Decision:** **REJECT & OVERRIDE** (Decided by **Valentina Gómez**)
- **Technical Rationale:** Fixed `waitForTimeout()` calls constitute the **Flaky Sleeper** anti-pattern banned by the Impl-2 rubric. Enforced strict Page Object encapsulation (`tests/e2e/pages/UsageDashboardPage.ts`), `waitForFunction` reactive state-attribute transitions (`waitForMeterState`), auto-retrying Playwright `await expect(dashboard.meterBar).toHaveCSS(...)` assertions, consistent number formatting on initial SSR + JS refresh, and automatic `trace: 'on-first-retry'` / `--trace on` forensic ZIP capture.
- **Verification:** `npx playwright test --trace on` -> **3 passed** (zero `waitForTimeout` / `time.sleep` in codebase); clean passing trace archived at `docs/evidence/playwright-pass-trace.zip`.

---

### Entry D-16: Exposing Impl-2 Routes in OpenAPI Contract & Adding Story 8.6 Unit Tests *(Critical Test & Contract Correction #3)*
- **Phase / Story:** Stories 8.4, 8.5, 8.6 — Contract & API Review
- **Persona / Agent:** AI Remediation Audit
- **Prompt (Summary):** *"Make Swagger `/docs` reflect Impl-2 endpoints and ensure every new route is tested in Pytest."*
- **AI Output (Summary):** Stories 8.4 (`/api/v1/quota/reserve`), 8.5 (`/api/v1/quota/cron/midnight-reset`), and 8.6 (`/student/quota`) had been marked `include_in_schema=False`, hiding all Impl-2 work from `/docs` and bypassing `tests/contract/test_openapi_contract.py` (which still validated an Impl-1 YAML). Additionally, initially setting `response_class=HTMLResponse` on `/student/quota` broke error schema validation (`text/html` on 422/503 instead of `ErrorBody` JSON).
- **Human Decision:** **REJECT & FIX** (Decided by **Alexis Delgado**)
- **Adopted Design:** Removed `include_in_schema=False` from all Impl-2 routes, declared explicit `200 text/html` content + JSON `ErrorBody` `422`/`503` responses on `/student/quota`, upgraded `docs/contracts/openapi.yaml` to **v1.2.0**, and added `tests/unit/test_story_8_6_dashboard.py` (4 tests covering Green, Amber, Red, and `422` validation).
- **Verification:** `pytest tests/contract/test_openapi_contract.py` -> **5 passed**; full suite -> **97 passed**.

---

### Entry D-17: Benchmarking and Reverting AnyIO Threadpool Inflation; Adopting SQLite WAL
- **Phase / Story:** Story 8.5 — Concurrency & SQLite Hardening
- **Persona / Agent:** Performance Tuning Review
- **Prompt (Summary):** *"Eliminate SQLite lock errors and improve concurrency under 50 simultaneous readers during 2,000-bucket rollover."*
- **AI Output (Summary):** Proposed combining SQLite WAL (`PRAGMA journal_mode=WAL`, `pool_size=25`) with raising `anyio.to_thread.current_default_thread_limiter().total_tokens = 100` in `src/main.py`.
- **Human Decision:** **EXPERIMENT & REVERT LIMITER / KEEP WAL** (Decided by **Alexis Delgado**)
- **Evidence & Rationale:** Reproducible 50-thread `httpx` keep-alive benchmark against 4 Uvicorn workers proved that allowing 100 concurrent threadpool handlers caused severe SQLite write-lock starvation during the 2,000-row rollover (`3,707.7 ms` reset, `14` HTTP errors). **Reverted** the AnyIO `total_tokens = 100` override while retaining SQLite WAL mode (`src/adapters/outbound/db.py`), which allows concurrent readers without blocking writers and immediately restored **420.7 ms** reset time and **0 read errors across 3,487 reads**. The raw console output of this httpx benchmark was not preserved; the verifiable Story 8.5 evidence is the k6 runs of D-22.

---

### Entry D-18: Separating Story 8.5 SLA Gate from Cross-Subsystem PRD `NFR-1` Target *(later corrected by D-22)*
- **Phase / Story:** Story 8.5 — `tests/nfr/quota-batch-reset.js`
- **Persona / Agent:** TEA NFR Review
- **Prompt (Summary):** *"Ensure `tests/nfr/quota-batch-reset.js` accurately enforces Story 8.5's BDD criteria in CI."*
- **AI Output (Summary):** `quota-batch-reset.js` failed the CI gate on `concurrent_read_latency_ms: ['p(95)<50']`, conflating PRD `NFR-1` (a 50 ms p95 budget for PostgreSQL single-key admission) with Story 8.5 (2,000-row midnight rollover in `< 2.0 s` with zero read lock timeouts).
- **Human Decision:** **MODIFY** (Decided by **Valentina Gómez**)
- **Technical Rationale:** Story 8.5 explicitly specifies two blocking pass criteria: batch reset `< 2.0 s` and `0` read lock/timeout errors while 50 readers run concurrently, plus verification of all 2,000 zero balances. Updated `quota-batch-reset.js` thresholds to match Story 8.5's exact spec while preserving `concurrent_read_latency_ms` trend reporting in `summaryTrendStats` and documenting `NFR-1` PostgreSQL scope honestly in `docs/traceability-matrix.md`.
- **Retrospective note:** removing the `p95 < 50 ms` threshold without a replacement left the k6 gate with no latency budget at all, and no passing k6 run was re-captured. D-22 corrects both.

---

### Entry D-19: Fixing Zero-Friction Out-of-the-Box Execution (Python CLI, Docker, Playwright Windows)
- **Phase / Story:** Delivery Execution & Environment Portability
- **Persona / Agent:** Build Verification Review
- **Prompt (Summary):** *"Make the repository runnable in one command across Python CLI, pytest, ruff, Docker Compose, and Playwright on Windows/Linux."*
- **Human Decision:** **FIX & HARDEN** (Decided by **Alexis Delgado**)
- **Concrete Patches Applied:**
  1. Injected project root into `sys.path` inside `src/main.py` so `python src/main.py` succeeds directly without `ModuleNotFoundError: No module named 'src'`.
  2. Removed unused `QuotaExceededError` import in `src/adapters/inbound/errors.py` (restoring `ruff check .` -> `0 errors`).
  3. Updated `tests/e2e/playwright.config.ts` (`process.platform === "win32" ? "python" : "python3"`) and added `"test:e2e:trace": "playwright test --trace on"` to `package.json`.
  4. Updated `Dockerfile` (`COPY src ./src` before `pip install .`) and `docker-compose.yml` (`ADMIN_TOKEN=${ADMIN_TOKEN:-dev-local-admin-token}`).
  5. Added root `README.md`, root `run_quality_gate.py`, and root `.github/workflows/ci-quality-gate.yml` so evaluators can launch checks from either archive root or `academic-ai-compute-tuqs/`.

---

### Entry D-20: Automating CI Quality Gate & Final Governance Sign-Off (Points 4 & 5)
- **Phase / Story:** Release Governance — Points 4 & 5 Completion
- **Persona / Agent:** Full Remediation Ceremony
- **Human Decision:** **APPROVE & SIGN OFF** (Decided by **Alexis Delgado** & **Valentina Gómez**)
- **Deliverables Verified:**
  - Single-command runner `python run_quality_gate.py --e2e` and GitHub Actions workflow `.github/workflows/ci-quality-gate.yml` executing Lint, Pytest (`>= 90%` branch coverage), Playwright E2E (`--trace on` with artifact upload of `trace.zip`), and k6 Story 8.5 NFR checks.
  - Complete `docs/traceability-matrix.md` awarding **PASS** with zero unmapped implemented requirements and clear deferred platform boundaries.
  - Synchronized `academic-ai-compute-tuqs-bmad/` documentation, sprint tracker, traceability matrix, and AI governance log.

---

### Entry D-21: Pinning the Ruff Rule Set So the Gate Is Reproducible
- **Date:** 2026-12-07
- **Phase / Story:** Release Governance — CI/CD reproducibility (Point 4)
- **Persona / Agent:** Claude (independent audit of the submitted archive, run on a clean virtual environment)
- **Prompt (Summary):** *"Audit the Impl-2 delivery from scratch: run the service, ruff, pytest, Playwright and k6, and check traceability and CI against the rubric."*
- **AI Output (Summary):** `pip install -e ".[dev]"` resolved ruff 0.17.6; `ruff check .` reported 103 findings (`UP`, `B`, `I`, `BLE`, ...), so `python run_quality_gate.py` stopped with `FAIL: Ruff lint check failed.` The team's own evidence had used ruff 0.11.2, where the default rule set is smaller.
- **Human Decision:** **ACCEPT & FIX** (Decided by **Alexis Delgado**)
- **Technical Rationale:** A quality gate that depends on whichever linter version is newest on the day of evaluation is not reproducible. Declaring the rule set explicitly makes the result independent of the ruff version; the upper bound on the version keeps the installed tool consistent with the evidence.
- **Artifacts Changed:** `pyproject.toml` (`[tool.ruff.lint] select`, `ruff>=0.3.0,<0.12`), `run_quality_gate.py` (`--cov-fail-under=90`, as in CI).
- **Verification:** `ruff check .` -> All checks passed on ruff 0.11.13 and on ruff 0.17.6. First executed GitHub Actions run of the workflow: [run 47951478783](https://github.com/Alexis1661/academic-ai-compute-tuqs/actions/runs/47951478783), all 4 jobs successful.

---

### Entry D-22: Restoring a Real Latency Budget and a Non-Vacuous Teardown in the k6 Gate *(Critical Test Correction #4)*
- **Date:** 2026-12-07
- **Phase / Story:** Story 8.5 — Flow D (`tests/nfr/quota-batch-reset.js`)
- **Persona / Agent:** Claude (independent delivery audit)
- **AI Output (Summary):** Every delivered k6 log (`docs/evidence/k6-run-*.txt`) ended with `thresholds on metrics 'concurrent_read_latency_ms' have been crossed` (exit 99), `k6-conditions.md` reported `FAIL p95`, yet the matrix reported PASS based on an httpx benchmark without raw output. The current script had no latency threshold, and its teardown would pass even if the reset did nothing: the balance API returns `tokens_used = 0` and the default limit for an absent row, and the seeded limit was the default.
- **Human Decision:** **ACCEPT & FIX** (Decided by **Alexis Delgado**)
- **Technical Rationale:** A gate must carry a latency budget that the reference environment can be held to, and every assertion must be able to fail (Blindly Green trap). The read budget `p95 < 1,000 ms`, `p99 < 1,500 ms` stays below the 2 s read timeout on the SQLite reference environment; `NFR-1` (PostgreSQL admission) is mapped separately as DEFERRED. Seeding a non-default limit (120,000) means the teardown only passes if the reset physically created each current-period row and carried the limit forward.
- **Artifacts Changed:** `tests/nfr/quota-batch-reset.js`, `docs/evidence/k6-conditions.md`, new `docs/evidence/k6-*-impl2-final-run{1,2}.*`.
- **Verification:** k6 v2.4.0, two runs on fresh databases, exit 0: reset 42 ms / 168 ms; 0 read errors over 4,042 / 4,468 reads; p95 133.44 / 159.83 ms; p99 204.31 / 197.91 ms; SQL audit confirms 2,000 prior rows unchanged and 2,000 current rows at 0. The CI `nfr-k6-gate` job of [run 47951478783](https://github.com/Alexis1661/academic-ai-compute-tuqs/actions/runs/47951478783) also passed: reset 78 ms, 0 errors over 13,768 reads, p95 39.46 ms.

---

### Entry D-23: Reproducible Red-Phase Replay for Story 8.4 (Flow A)
- **Date:** 2026-12-07
- **Phase / Story:** Story 8.4 — Flow A (ATDD-First, `AD-19`)
- **Persona / Agent:** Claude (independent delivery audit)
- **AI Output (Summary):** The walkthrough cited a red-phase baseline of `1 passed, 7 skipped` from the Solu-2 scaffold. That scaffold turns `NotImplementedError` into `pytest.skip`, so no test was shown failing; the Story 8.4 test file itself states that the historical red-phase console output is unavailable.
- **Human Decision:** **ACCEPT & FIX** (Decided by **Alexis Delgado**)
- **Technical Rationale:** The original red run cannot be recreated after the fact, and presenting a new run as the original would be false. Instead, `scripts/replay_atdd_red_phase.py` replays the cycle on demand in a temporary copy of the project and labels its output as a retroactive replay: (1) the port stub raising `NotImplementedError`, (2) a naive check-then-act read-modify-write, and (3) the production code.
- **Artifacts Changed:** `scripts/replay_atdd_red_phase.py`, `docs/evidence/atdd-red-phase-8-4-replay.txt`.
- **Verification:** (1) `4 failed, 1 passed`; (2) `1 failed, 4 passed` with `assert [200, 200] == [200, 429]` (both racing requests approved: the overdraft); (3) `5 passed`. Three further replays gave the same red, red, green verdict.
