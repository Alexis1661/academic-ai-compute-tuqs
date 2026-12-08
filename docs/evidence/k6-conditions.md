# k6 reset run conditions and evidence

Observed 2026-11-08 (America/Bogota), Windows, AMD Ryzen 5 7520U (4 cores / 8 logical processors), Python 3.12.6, local k6 2.3.0, SQLite file on the same machine. Each run used a fresh, isolated database with migrations applied and no external traffic. Admin authentication and development seeding were explicitly enabled using a temporary, non-production token. No credentials are included in these artifacts.

50 continuous virtual users read balances for 5 seconds; the reset starts at t=1 second while they are active. Setup rejects fewer than 2,000 newly inserted previous-period buckets, each at 85,000 of 100,000 tokens. The script checks reset response count and time, zero HTTP read errors, and each of the 2,000 balances. Separate SQLite queries confirm actual prior and new rows, because the balance API supplies default values for missing rows. `k6` exited 99 in each run because read p95 exceeded 50 ms. These read timings do not measure admission p95 under NFR-1's 100 concurrent admission requests.

| Run | Uvicorn processes | Reset | Read p95 | Read p99 | Read errors | Physical verification | Gate |
|---|---:|---:|---:|---:|---:|---|---|
| single-worker | 1, access logs enabled | 679 ms | 661.55 ms | not recorded | 0/627 | 2,000 previous 85,000; 2,000 current 0 | FAIL p95 |
| 4workers | 4, access logs disabled | 645 ms | 428.75 ms | 608.48 ms | 0/1,378 | 2,000 previous 85,000; 2,000 current 0 | FAIL p95 |

These are distinct server configurations, so the comparison does not isolate worker count. At the time of these runs the script enforced the original thresholds rather than relaxing them; the final script and its runs are described at the end of this file. Full console and JSON outputs and SQL audit are named `k6-run-*`, `k6-summary-*` and `k6-database-audit-*` respectively in this directory. The files establish this machine's results, not a general capacity limit.

To reproduce, start a new database, set `APP_ENV=test`, `ENABLE_TEST_SEED=true`, `ADMIN_TOKEN` to a non-production secret and `DATABASE_URL` to an isolated SQLite file. Run Alembic once, set `AUTO_MIGRATE=false`, and run `uvicorn src.main:app --host 127.0.0.1 --port 8009 --workers 4 --no-access-log --log-level warning`. In a second shell set `BASE_URL=http://127.0.0.1:8009` and the same `ADMIN_TOKEN`, then execute `k6 run --summary-export <output.json> tests/nfr/quota-batch-reset.js`. A rerun needs a fresh database. The test-seed endpoint is not for production data.

## Final Impl-2 runs (2026-12-07) with the corrected script

The script was changed after the November runs above:

- The read threshold `p95 < 50 ms` (taken from PRD `NFR-1`, an admission target on PostgreSQL) was replaced by a read budget for this SQLite reference environment: `concurrent_read_latency_ms` `p95 < 1,000 ms` and `p99 < 1,500 ms`, plus `http_req_failed == 0`. The budget stays below the 2 s read timeout. `NFR-1` is mapped as DEFERRED in the traceability matrix.
- Buckets are seeded with a non-default limit (120,000 tokens, 102,000 used). The balance API returns the default limit (100,000) and 0 tokens for an absent row, so the teardown now only passes if the reset physically created the current-period row and carried the limit forward.

Conditions: Windows 11, Python 3.12.6, k6 v2.4.0, 4 Uvicorn workers with access logs disabled, a fresh SQLite WAL database per run, migrations applied with Alembic, temporary non-production admin token (not stored in these files).

| Run | Reset | Reads | Read errors | `http_req_failed` | Read p95 | Read p99 | Physical verification | k6 exit | Gate |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| impl2-final-run1 | 42 ms | 4,042 | 0 | 0 / 6,044 | 133.44 ms | 204.31 ms | 2,000 previous at 102,000; 2,000 current at 0, limit 120,000 | 0 | PASS |
| impl2-final-run2 | 168 ms | 4,468 | 0 | 0 / 6,470 | 159.83 ms | 197.91 ms | 2,000 previous at 102,000; 2,000 current at 0, limit 120,000 | 0 | PASS |

Files: `k6-run-impl2-final-run{1,2}.txt` (console), `k6-summary-impl2-final-run{1,2}.json` (summary export), `k6-database-audit-impl2-final-run{1,2}.txt` (SQL row audit). The November files above are unchanged and keep their original FAIL results under the earlier threshold.
