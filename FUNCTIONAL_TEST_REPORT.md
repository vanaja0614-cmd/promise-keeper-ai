# PromiseKeeper AI — Phase 9 Functional Test Report

**Date:** 2026-12-19  
**Role:** Senior Manual & Automated QA Engineer  
**Test Execution Command:**  
`python -m pytest promise-keeper-integration/backend/test_functional_qa.py promise-keeper-integration/backend/test_ai_integration.py promise-keeper-integration/backend/test_database.py promise-keeper-integration/backend/test_unified_api.py promise-keeper-integration/backend/test_auth.py -v`  
**Final Suite Result:** **35 passed, 1 warning in 13.63s**  
**Frontend Build Verification:** `npm --prefix frontend/frontend run build` → **Passed (`✓ built in 3.23s`)**

---

## 1. Reproducible Bugs Found & Fixed During Phase 9

| Bug ID | Module | Root Cause Identified on Initial Run | Fix Applied & Retested |
|---|---|---|---|
| **BUG-01** | Core Validation Handler (`Orders`) | `validation_exception_handler` in [`app/core/errors.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/core/errors.py) threw `TypeError: Object of type Decimal is not JSON serializable` (`500`) on invalid negative `Decimal` fields (`amount=-1`). | Wrapped `exc.errors()` with `fastapi.encoders.jsonable_encoder(...)`; retested `422` cleanly. |
| **BUG-02** | Orders (`orders.py`) | `/api/v1/orders` and `/api/orders/` lacked `ensure_record_access` ownership filtering, allowing Agent B to read/modify Agent A's orders. | Added `ensure_record_access` and customer-owner filtering in [`app/routes/orders.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/routes/orders.py); retested `403`. |
| **BUG-03** | Refunds (`refunds.py`) | Allowed duplicate active refunds (`201` instead of `409`), allowed refund amounts exceeding order totals, lacked cross-agent ownership checks, and allowed non-supervisor agents to mark refunds `completed`. | Added active-refund duplicate check (`409`), order-total cap (`400`), `ensure_record_access` (`403`), and supervisor/admin gate (`403`) on `approved`/`completed` transitions in [`app/routes/refunds.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/routes/refunds.py); retested. |
| **BUG-04** | Tickets (`tickets.py`) | `/api/v1/tickets` lacked `PATCH /api/v1/tickets/{ticket_id}` (`404 Not Found`), preventing v1 ticket status updates. | Added `PATCH /api/v1/tickets/{ticket_id}` with ownership checks in [`app/routes/tickets.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/routes/tickets.py); retested `200`. |
| **BUG-05** | Input Validation (`schemas.py`) | Whitespace-only strings (`"     "`) bypassed `min_length` checks on `CommitmentCreateV1.promise`, `CommitmentCreate.promise_description`, `TicketCreateV1.description`, and `RefundCreate.reason`. | Added Pydantic `@field_validator` strip checks in [`app/schemas.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/schemas.py); retested `422`. |

---

## 2. Functional Test Results Matrix

| Test ID | Module | Test scenario | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| **CS-01** | Customer Support | Submit valid query (`POST /api/v1/ai/support`) with Groq configured | `200 OK` with grounded `ai_response` | `200 OK` (`"Order ORD-88213 is Delayed."`; live Phase 8 test also returned `200 OK`) | **PASS** |
| **CS-02** | Customer Support | Invalid customer (`C-MISSING`) and blank message (`"   "`) | `404` / `422` | Observed `404` and `422` | **PASS** |
| **CS-03** | Customer Support | Missing required `message` field | `422` | Observed `422` | **PASS** |
| **CS-04** | Customer Support | Unauthenticated request (`POST /api/v1/ai/support`) | `401` | Observed `401` | **PASS** |
| **CS-05** | Customer Support | Groq `503` external failure | `503` | Observed `503` | **PASS** |
| **CS-06** | Customer Support | Database persistence of AI audit record | `AuditRecord` saved | Verified `AuditRecord(action="ai_support_interaction")` count `>= 1` in SQLite | **PASS** |
| **CM-01** | Customer Memory | Retain verified commitment (`POST /api/v1/memories/retain/{id}`) | `201 Created` | Observed `201 Created` | **PASS** |
| **CM-02** | Customer Memory | Duplicate retain for same commitment | `409 Conflict` | Observed `409 Conflict` | **PASS** |
| **CM-03** | Customer Memory | Recall memories by category (`GET /api/v1/memories/recall`) | `200 OK` with matches | Observed `200 OK` (`len >= 1`) | **PASS** |
| **CM-04** | Customer Memory | Missing `content` on `/memory/retain` & nonexistent customer on `/memory/recall` | `422` / `404` | Observed `422` and `404` | **PASS** |
| **CM-05** | Customer Memory | Unauthenticated `/api/v1/memories` | `401` | Observed `401` | **PASS** |
| **CM-06** | Customer Memory | Backend failure (missing `HINDSIGHT_API_KEY`) | `503` | Observed `503` | **PASS** |
| **CM-07** | Customer Memory | Customer memory isolation (`C-1042` vs `C-1038`) | Only `C-1042` returned | Observed `["Only C-1042"]` (`C-1038` stripped; live Phase 8 check also confirmed `leaked_marker_found: False`) | **PASS** |
| **OR-01** | Orders | Create order (`POST /api/orders/`) and retrieve (`GET /api/v1/orders/{id}`) | `201` and `200` (`total=79.5`) | Observed `201` and `200` (`total == 79.5`) | **PASS** |
| **OR-02** | Orders | Duplicate `order_number` submission | `409 Conflict` | Observed `409 Conflict` | **PASS** |
| **OR-03** | Orders | Negative `amount` (`-1`) and nonexistent order ID | `422` and `404` | Observed `422` and `404` (after `BUG-01` fix) | **PASS** |
| **OR-04** | Orders | Missing required fields on order creation | `422` | Observed `422` | **PASS** |
| **OR-05** | Orders | Unauthenticated (`401`) and Agent B accessing Agent A's order (`403`) | `401` / `403` | Observed `401` and `403` (after `BUG-02` fix) | **PASS** |
| **RF-01** | Refunds | Create valid refund (`POST /api/v1/refunds`) | `201 Created` | Observed `201 Created` | **PASS** |
| **RF-02** | Refunds | Duplicate refund request on same order | `409 Conflict` | Observed `409 Conflict` (after `BUG-03` fix) | **PASS** |
| **RF-03** | Refunds | Zero `amount` and missing required fields | `422` | Observed `422` | **PASS** |
| **RF-04** | Refunds | Unauthorized refund prevention (`401` unauth, `403` cross-agent, `403` agent payout, `200` supervisor) | `401`, `403`, `403`, `200` | Observed `401`, `403`, `403`, `200` (after `BUG-03` fix) | **PASS** |
| **TK-01** | Tickets | Create ticket, `PATCH /api/v1/tickets/{id}` status to `Resolved`, fetch & post messages | `201`, `200`, `200`, `201` | Observed `201`, `200`, `200`, `201` (after `BUG-04` fix) | **PASS** |
| **TK-02** | Tickets | Missing required fields on ticket creation | `422` | Observed `422` | **PASS** |
| **TK-03** | Tickets | Unauthenticated access (`401`) & cross-agent ticket update (`403`) | `401` / `403` | Observed `401` and `403` | **PASS** |
| **CV-01** | Commitment Verification | Create, verify (`Fulfilled`), and block post-verification edit/delete (`409`) | `201`, `200`, `409` | Observed `201`, `200`, `409` | **PASS** |
| **CV-02** | Commitment Verification | Whitespace-only promise (`"     "`) and missing required fields | `422` | Observed `422` (after `BUG-05` fix) | **PASS** |
| **CV-03** | Commitment Verification | Automated refund/due-date verification (`POST /api/commitments/{id}/verify`) | `200` (`Fulfilled` / `verified`) | Observed `200` (`verified`, `Fulfilled`) in `test_unified_api.py` | **PASS** |
| **CV-04** | Commitment Verification | Unauthorized (`401` / `403`) & SQLite persistence check | `401`, `403`, persisted `Fulfilled` | Observed `401`, `403`, and persisted `Fulfilled` in DB | **PASS** |
| **AU-01** | Authentication | Invalid/missing register (`422`), valid register (`200`), duplicate email (`409`) | `422`, `200`, `409` | Observed `422`, `200`, `409` | **PASS** |
| **AU-02** | Authentication | Invalid login (`401`), valid login (`200`), `/me` (`200`), logout (`200`), token reuse (`401`), protected route (`401`) | `401`, `200`, `200`, `200`, `401`, `401` | Observed all expected status codes | **PASS** |
| **AU-03** | Authentication | Login/register rate limiting (`429`) & live multi-process DB persistence | `429` + persistence | Observed `429` in `test_auth.py`; DB persistence in `test_database.py` | **PASS** |
| **UI-01** | Frontend Build & Type Safety | `tsc -b && vite build` after all backend/frontend updates | 0 TS errors, clean dist | `✓ built in 3.23s` | **PASS** |
| **UI-02** | Interactive Browser DOM E2E | Click-through browser test in live Chromium against Vite + Uvicorn | Interactive UI flows pass | Not executed in a headless browser session in Phase 9 (API + CORS replay verified in Phase 7) | **NOT TESTED** |
