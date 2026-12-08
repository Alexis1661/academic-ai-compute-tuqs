# Contracts

| File | Scope | Status |
|---|---|---|
| [`openapi.yaml`](openapi.yaml) | Impl-2 v1.2.0: Stories 8.1–8.6 (`/tokens/*`, `/quota/reserve`, `/quota/cron/midnight-reset`, `/student/quota`, `/health`, `/fleet`) | **Active.** Enforced against the FastAPI app by `tests/contract/test_openapi_contract.py` |
| [`solu2/openapi-solu2.yaml`](solu2/openapi-solu2.yaml) | Solu-2 full multi-bucket reservation API (`reserveTokens`, `commitUsage`, `updateAllocation`) | Archived baseline design |
| [`solu2/contracts-solu2.md`](solu2/contracts-solu2.md) | Solu-2 formal (P, Q, I) contracts and error catalog | Archived baseline design |

All Impl-1 and Impl-2 endpoints follow the Annex stories for Module 8 (Stories 8.1–8.6). Schema drift between the running FastAPI OpenAPI specification and [`openapi.yaml`](openapi.yaml) causes `tests/contract/test_openapi_contract.py` to fail automatically.
