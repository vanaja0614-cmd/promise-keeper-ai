# PromiseKeeper AI — Functional Test Cases (Phase 9)

**Date:** 2026-12-19  
**Role:** Senior Manual & Automated QA Engineer  
**Scope:** All 7 functional modules across Valid input, Invalid input, Missing required fields, Duplicate submission, Unauthorized operation, Backend failure, and Database persistence.

---

## Test Case Matrix

| Test ID | Module | Test Scenario | Expected Result |
|---|---|---|---|
| **CS-01** | Customer Support | Submit valid customer query (`POST /api/v1/ai/support`) with Groq configured | `200 OK` with grounded `ai_response` referencing verified DB records |
| **CS-02** | Customer Support | Submit query with invalid customer ID (`C-MISSING`) or whitespace-only message | `404` for missing customer; `422` for blank message |
| **CS-03** | Customer Support | Submit query missing required `message` field | `422 Validation failed for request payload` |
| **CS-04** | Customer Support | Submit query without JWT bearer token | `401 Authentication required` |
| **CS-05** | Customer Support | Submit query during Groq `503` service outage | `503 AI support service is temporarily unavailable` |
| **CS-06** | Customer Support | Verify AI interaction persists `AuditRecord` in DB | `audit_records` row with `action="ai_support_interaction"` saved |
| **CM-01** | Customer Memory | Retain verified commitment outcome (`POST /api/v1/memories/retain/{id}`) | `201 Created` returning `MEM-{id}` |
| **CM-02** | Customer Memory | Duplicate retain on already-retained commitment | `409 Conflict` (`already been retained`) |
| **CM-03** | Customer Memory | Recall memories by category (`GET /api/v1/memories/recall`) | `200 OK` with matching memory list |
| **CM-04** | Customer Memory | Cloud memory retain missing `content` / invalid customer on recall | `422` on missing field; `404` on nonexistent customer |
| **CM-05** | Customer Memory | Access `/api/v1/memories` without token | `401 Authentication required` |
| **CM-06** | Customer Memory | Cloud memory operation with missing `HINDSIGHT_API_KEY` | `503 Hindsight memory service is not configured` |
| **CM-07** | Customer Memory | Verify cross-customer isolation (`customer:C-1042` vs `customer:C-1038`) | Only `C-1042` memories returned; `C-1038` memories stripped |
| **OR-01** | Orders | Create order (`POST /api/orders/`) and retrieve (`GET /api/v1/orders/{id}`) | `201 Created` and `200 OK` with exact amount/details |
| **OR-02** | Orders | Duplicate `order_number` submission | `409 Conflict` |
| **OR-03** | Orders | Invalid negative `amount` (`-1`) or nonexistent order ID | `422` JSON validation response; `404` for missing order |
| **OR-04** | Orders | Create order missing required `order_number` / `product_name` | `422 Validation failed` |
| **OR-05** | Orders | Unauthenticated order list (`401`) & Agent B reading Agent A's order (`403`) | `401` without token; `403` cross-user access denied |
| **RF-01** | Refunds | Create valid refund (`POST /api/v1/refunds`) for owned order | `201 Created` (`status="pending"`), order `refund_status` updated |
| **RF-02** | Refunds | Duplicate refund request on order with active refund | `409 Conflict` (`already exists for this order`) |
| **RF-03** | Refunds | Invalid refund (`amount=0`) or missing `reason` / `amount` | `422 Validation failed` |
| **RF-04** | Refunds | Unauthorized refund prevention (unauth `401`, cross-agent `403`, agent payout approval `403`) | Agents blocked (`403`) from approving/completing refunds; Supervisor allowed (`200`) |
| **TK-01** | Tickets | Create ticket (`POST /api/v1/tickets`), update status (`PATCH /api/v1/tickets/{id}`), fetch & post messages | `201`, `200` (`status="Resolved"`), `200`, `201` |
| **TK-02** | Tickets | Create ticket missing required fields (`category`, `description`, etc.) | `422 Validation failed` |
| **TK-03** | Tickets | Unauthenticated ticket access (`401`) & cross-agent ticket update (`403`) | `401` and `403` enforced |
| **CV-01** | Commitment Verification | Create commitment, verify (`Fulfilled`), attempt post-verification edit/delete | Create `201`, verify `200`, edit/delete after verification blocked `409` |
| **CV-02** | Commitment Verification | Whitespace-only promise (`"     "`) or missing required fields | `422 Validation failed` |
| **CV-03** | Commitment Verification | Automated refund/due-date verification (`POST /api/commitments/{id}/verify`) | Marks `verified`/`Fulfilled` when linked refund is completed |
| **CV-04** | Commitment Verification | Unauthorized access (`401` missing token, `403` cross-agent detail) & DB persistence | `401` / `403` enforced; verified state persisted in SQLite |
| **AU-01** | Authentication | Register invalid/missing fields (`422`), valid register (`200`), duplicate email (`409`) | Enforced cleanly with Argon2id hashing |
| **AU-02** | Authentication | Invalid login (`401`), valid login (`200`), protected `/me` (`200`), logout (`200`) & token reuse (`401`) | Revoked token rejected immediately (`401 Token has been revoked`) |
| **AU-03** | Authentication | Rate limit on login & register (>5/min) and interactive browser UI login/logout test | Backend rate limit `429`; browser UI DOM interaction check |
