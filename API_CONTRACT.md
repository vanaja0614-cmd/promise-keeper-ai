# PromiseKeeper AI — Complete API Contract (Phase 3)

**Date:** 2026-12-19  
**Base URL (Local):** `http://127.0.0.1:8000`  
**Unified Standard:** All protected endpoints require `Authorization: Bearer <access_token>` (JWT HS256). Existing `/api/*`, `/promise/*`, `/memory/*`, and `/customer/*` routes are preserved as compatibility endpoints (with auth enforced) or mapped cleanly to `/api/v1/*` with zero silent removals.

---

## 1. System, Health & Authentication

| Method | URL | Source | Auth | Request Schema | Response Schema | Status Codes | Error Cases | Target Disposition |
|---|---|---|---|---|---|---|---|---|
| `GET` | `/` | Integration BE / `PromiseKeeperAI` | Public | None | `{"message": str, "status": str}` | `200` | None | Keep on unified root |
| `GET` | `/health` | Integration BE | Public | None | `{"status": "healthy", "application": "PromiseKeeper AI"}` | `200` | None | Keep (alias to `/api/v1/health`) |
| `GET` | `/api/v1/health` | Frontend BE | Public | None | `{"status": "healthy", "database": str, "demo_seed": str, "ai": "configured"\|"not_configured", "hindsight": "configured"\|"not_configured"}` | `200` | None | **Canonical Health Endpoint** |
| `GET` | `/health/database` | Integration BE | Admin JWT *(was Public)* | None | `{"status": "connected"\|"error", "database": "available"\|"unavailable"}` | `200`, `401`, `403`, `503` | `401` unauthenticated, `403` non-admin, `503` DB unreachable (sanitized, no `str(error)`) | Keep with Admin guard + sanitized error |
| `GET` | `/database/tables` | Integration BE | Admin JWT *(was Public)* | None | `{"tables": list[str], "total_tables": int}` | `200`, `401`, `403` | `401` unauthenticated, `403` non-admin | Keep with Admin guard |
| `POST` | `/api/v1/auth/register` | Frontend BE | Public | `UserCreate {name: str(2..120), email: EmailStr, password: str(8..128)}` | `TokenOut {access_token: str, token_type: "bearer", user: UserOut}` | `200` *(or `201`)*, `409`, `422` | `409` duplicate email, `422` weak/short password or invalid email | **Canonical** |
| `POST` | `/api/v1/auth/login` | Frontend BE | Public (5/min IP limit) | `LoginCreate {email: EmailStr, password: str(1..128)}` | `TokenOut {access_token: str, token_type: "bearer", user: UserOut}` | `200`, `401`, `422`, `429` | `401` wrong credentials, `429` rate limit exceeded | **Canonical** |
| `GET` | `/api/v1/auth/me` | Frontend BE | JWT | None | `UserOut {id: int, name: str, email: str, role: str}` | `200`, `401` | `401` missing/invalid/expired JWT or inactive user | **Canonical** |

---

## 2. Customers API

| Method | URL | Source | Auth | Request Schema | Response Schema | Status Codes | Error Cases | Target Disposition |
|---|---|---|---|---|---|---|---|---|
| `GET` | `/api/v1/customers` | Frontend BE | JWT | Query: optional `limit`, `offset` | `list[CustomerOut]` (`id`/`public_id`, `name`, `initials`, `email`, `phone`, `location`, `segment`, `joined`, `registration_date`, `risk`, `avatar_tone`, `previous_complaints`) | `200`, `401` | `401` unauthorized | **Canonical** |
| `GET` | `/api/v1/customers/{customer_id}` | Frontend BE | JWT | Path: `customer_id: str` (accepts `C-1042` or int ID) | `CustomerOut` | `200`, `401`, `404` | `404` customer not found | **Canonical** |
| `POST` | `/api/customers/` | Integration BE | JWT | `CustomerCreate {name: str(2..150), email: EmailStr, phone?: str}` | `CustomerResponse {id: int, public_id: str, name, email, phone, created_at}` | `201`, `401`, `409`, `422` | `409` duplicate email, `422` validation error | Keep + expose at `POST /api/v1/customers` |
| `GET` | `/api/customers/` | Integration BE | JWT | None | `list[CustomerResponse]` | `200`, `401` | `401` unauthorized | Keep compatibility alias |
| `GET` | `/api/customers/{customer_id}` | Integration BE | JWT | Path: `customer_id: int\|str` | `CustomerResponse` | `200`, `401`, `404` | `404` not found | Keep compatibility alias |
| `PUT` | `/api/customers/{customer_id}` | Integration BE | JWT | `CustomerUpdate {name?, email?, phone?}` | `CustomerResponse` | `200`, `401`, `404`, `409`, `422` | `404` not found, `409` email collision | Keep + expose at `PATCH /api/v1/customers/{id}` |
| `DELETE` | `/api/customers/{customer_id}` | Integration BE | Admin JWT | Path: `customer_id: int\|str` | `{"message": "Customer deleted successfully."}` | `200`, `401`, `403`, `404`, `409` | `403` non-admin, `404` not found, `409` has related orders/refunds/tickets/commitments | Keep with Admin guard |

---

## 3. Orders & Refunds APIs

### 3.1 Orders
| Method | URL | Source | Auth | Request Schema | Response Schema | Status Codes | Error Cases | Target Disposition |
|---|---|---|---|---|---|---|---|---|
| `GET` | `/api/v1/orders` | Frontend BE | JWT | Query: `customer_id?: str` | `list[OrderOut]` (`id`/`public_id`, `customer_id`, `date`, `expected_delivery`, `total`, `status`, `payment_status`, `refund_status`, `replacement_status`, `items: list[str]`, `tracking`) | `200`, `401` | `401` unauthorized | **Canonical** |
| `GET` | `/api/v1/orders/{order_id}` | Frontend BE | JWT | Path: `order_id: str` (`ORD-88213` or int) | `OrderOut` | `200`, `401`, `404` | `404` order not found | **Canonical** |
| `PATCH` | `/api/v1/orders/{order_id}` | Frontend BE | JWT | `OrderUpdate {refund_status?, replacement_status?, status?, tracking_number?}` *(typed Pydantic schema, replacing raw `dict`)* | `OrderOut` | `200`, `401`, `404`, `422` | `404` order not found, `422` invalid status | **Canonical** |
| `POST` | `/api/orders/` | Integration BE | JWT | `OrderCreate {order_number, customer_id, product_name, amount >= 0, delivery_status, tracking_number?}` | `OrderResponse` | `201`, `401`, `404`, `409`, `422` | `404` customer missing, `409` duplicate `order_number` | Keep + expose at `POST /api/v1/orders` |
| `GET` | `/api/orders/` | Integration BE | JWT | None | `list[OrderResponse]` | `200`, `401` | `401` unauthorized | Keep compatibility alias |
| `GET` | `/api/orders/{order_id}` | Integration BE | JWT | Path: `order_id: int\|str` | `OrderResponse` | `200`, `401`, `404` | `404` order not found | Keep compatibility alias |
| `PUT` | `/api/orders/{order_id}` | Integration BE | JWT | `OrderUpdate {delivery_status?, tracking_number?}` | `OrderResponse` | `200`, `401`, `404`, `409` | `404` order/customer missing, `409` conflict | Keep compatibility alias |
| `DELETE` | `/api/orders/{order_id}` | Integration BE | Admin JWT | Path: `order_id: int\|str` | `{"message": "Order deleted successfully."}` | `200`, `401`, `403`, `404`, `409` | `404` missing, `409` linked to refunds/tickets | Keep with Admin guard |

### 3.2 Refunds
| Method | URL | Source | Auth | Request Schema | Response Schema | Status Codes | Error Cases | Target Disposition |
|---|---|---|---|---|---|---|---|---|
| `POST` | `/api/refunds/` | Integration BE | JWT | `RefundCreate {order_id, customer_id, amount > 0, reason(min 3)}` | `RefundResponse {id, order_id, customer_id, amount, reason, status, initiated_at, completed_at, transaction_reference}` | `201`, `400`, `401`, `404`, `409`, `422` | `400` customer does not own order, `404` order/customer missing, `422` `amount <= 0` | Keep + mirror at `/api/v1/refunds` |
| `GET` | `/api/refunds/` | Integration BE | JWT | None | `list[RefundResponse]` | `200`, `401` | `401` unauthorized | Keep + mirror at `/api/v1/refunds` |
| `GET` | `/api/refunds/{refund_id}` | Integration BE | JWT | Path: `refund_id: int\|str` | `RefundResponse` | `200`, `401`, `404` | `404` refund not found | Keep + mirror at `/api/v1/refunds/{id}` |
| `PUT` | `/api/refunds/{refund_id}` | Integration BE | JWT | `RefundUpdate {status: str, transaction_reference?: str}` | `RefundResponse` | `200`, `401`, `404`, `409`, `422` | `404` refund not found | Keep + sync `Order.refund_status` & `completed_at` when `"completed"` |

---

## 4. Support Tickets & Conversation Messages API

| Method | URL | Source | Auth | Request Schema | Response Schema | Status Codes | Error Cases | Target Disposition |
|---|---|---|---|---|---|---|---|---|
| `GET` | `/api/v1/tickets` | Frontend BE | JWT | Query: `customer_id?: str` | `list[TicketOut]` | `200`, `401` | `401` unauthorized | **Canonical** |
| `POST` | `/api/v1/tickets` | Frontend BE | JWT | `TicketCreate {customer_id, order_id?, category, description, priority("Low"\|"Medium"\|"High"), employee, department}` | `TicketOut` | `201`, `400`, `401`, `404`, `422` | `404` customer/order missing, `400` order ownership mismatch | **Canonical** (triggers background Hindsight retention + Activity) |
| `GET` | `/api/v1/tickets/{ticket_id}/messages` | Frontend BE | JWT | Path: `ticket_id: str` | `list[MessageOut {id, ticket_id, sender, text, time}]` | `200`, `401`, `404` | `404` ticket not found | **Canonical** |
| `POST` | `/api/v1/tickets/{ticket_id}/messages` | Frontend BE | JWT | `MessageCreate {text: str(1..4000), sender?: "agent"\|"customer"}` | `MessageOut` | `201`, `401`, `404`, `422` | `404` ticket not found, `422` empty/oversized message | **Canonical** |
| `POST` | `/api/tickets/` | Integration BE | JWT | `TicketCreate {customer_id: int, order_id?: int, issue_description(min 5), priority}` | `TicketResponse` | `201`, `400`, `401`, `404`, `409`, `422` | `400` customer does not own order, `404` customer/order missing | Keep compatibility alias |
| `GET` | `/api/tickets/` | Integration BE | JWT | None | `list[TicketResponse]` | `200`, `401` | `401` unauthorized | Keep compatibility alias |
| `GET` | `/api/tickets/{ticket_id}` | Integration BE | JWT | Path: `ticket_id: int\|str` | `TicketResponse` | `200`, `401`, `404` | `404` ticket not found | Keep compatibility alias |
| `PUT` | `/api/tickets/{ticket_id}` | Integration BE | JWT | `TicketUpdate {priority?, status?, customer_id?, order_id?}` | `TicketResponse` | `200`, `400`, `401`, `404`, `409` | `400` ownership mismatch, `404` missing | Keep compatibility alias |

---

## 5. Commitments & Verification APIs

### 5.1 Frontend-Aligned & Core Commitments
| Method | URL | Source | Auth | Request Schema | Response Schema | Status Codes | Error Cases | Target Disposition |
|---|---|---|---|---|---|---|---|---|
| `GET` | `/api/v1/commitments` | Frontend BE | JWT | Query: `customer_id?: str, status?: str` | `list[CommitmentOut]` (includes `history: list[str]`, `evidence_status`, `evidence`, `verified_at`) | `200`, `401` | `401` unauthorized | **Canonical** |
| `POST` | `/api/v1/commitments` | Frontend BE | JWT | `CommitmentCreate {customer_id, order_id, ticket_id?, promise(min 3), owner, department, deadline, deadline_date?}` | `CommitmentOut` | `201`, `401`, `404`, `422` | `404` customer/order/ticket missing, `422` invalid fields | **Canonical** (+ `AuditRecord` & `Activity`) |
| `PATCH` | `/api/v1/commitments/{commitment_id}` | Frontend BE | JWT | `CommitmentUpdate {promise?, owner?, department?, deadline?, deadline_date?, status?}` | `CommitmentOut` | `200`, `401`, `404`, `409`, `422` | `404` not found, `409` verified commitments (`Fulfilled`/`Failed`/`Insufficient Evidence`) locked | **Canonical** |
| `DELETE` | `/api/v1/commitments/{commitment_id}` | Frontend BE | JWT | Path: `commitment_id: str` | Empty (`204 No Content`) | `204`, `401`, `404`, `409` | `404` not found, `409` verified (`Fulfilled`/`Failed`) cannot be deleted | **Canonical** |
| `POST` | `/api/v1/commitments/{commitment_id}/verify` | Frontend BE | JWT | `VerifyRequest {result: "Fulfilled"\|"Failed"\|"Insufficient Evidence", source(min 3), evidence(min 3)}` | `CommitmentOut` | `200`, `401`, `404`, `422` | `404` not found, `422` invalid result | **Canonical** (creates `Verification` + `AuditRecord`) |
| `POST` | `/api/commitments/` | Integration BE | JWT | `CommitmentCreate {customer_id: int, ticket_id: int, refund_id?: int, promise_description, responsible_person?, responsible_department?, due_date: datetime}` | `CommitmentResponse` | `201`, `400`, `401`, `404`, `409`, `422` | `400` ticket/refund belongs to different customer, `404` entity missing | Keep compatibility alias |
| `GET` | `/api/commitments/` | Integration BE | JWT | None | `list[CommitmentResponse]` | `200`, `401` | `401` unauthorized | Keep compatibility alias |
| `GET` | `/api/commitments/{commitment_id}` | Integration BE | JWT | Path: `commitment_id: int\|str` | `CommitmentResponse` | `200`, `401`, `404` | `404` not found | Keep compatibility alias |
| `PUT` | `/api/commitments/{commitment_id}` | Integration BE | JWT | `CommitmentUpdate {responsible_person?, responsible_department?, due_date?}` | `CommitmentResponse` | `200`, `400`, `401`, `404`, `409` | `400` ownership mismatch, `404` missing | Keep compatibility alias |
| `POST` | `/api/commitments/{commitment_id}/verify` | Integration BE | JWT | None (automated check against linked `Refund` + `due_date`) | `CommitmentResponse` | `200`, `401`, `404`, `500` | `404` not found, `500` DB error | Keep as automated evidence verifier (also callable via `/api/v1/commitments/{id}/verify-evidence`) |

### 5.2 Unmerged Promise Tracking Routes (`origin/feature/promise-memory-routes` / `PromiseKeeperAI`)
| Method | URL | Source | Auth | Request Schema | Response Schema | Status Codes | Error Cases | Target Disposition |
|---|---|---|---|---|---|---|---|---|
| `POST` | `/promise/track` | `promise_tracking.py` | JWT *(was Public)* | `PromiseRequest {customer_id: str, order_id: str, promise_description: str, promised_by: YYYY-MM-DD}` | `{"success": true, "message": str, "promise_id": int, "customer_id": str, "order_id": str, "promised_by": str}` | `200`, `400`, `401`, `404`, `500` | `400` invalid ISO date, `404` customer/order missing | **Merge & Adapt** to write SQLAlchemy `Commitment` + Hindsight `retain` |
| `GET` | `/promise/check` | `promise_tracking.py` | JWT *(was Public)* | Query: `customer_id: str` | `{"success": true, "customer_id": str, "checked_on": ISO date, "overdue_count": int, "upcoming_count": int, "overdue_promises": list, "upcoming_promises": list}` | `200`, `401`, `500` | `401` unauthorized | **Merge & Adapt** to query SQLAlchemy `Commitment` (`Pending`) |
| `PUT` | `/promise/status` | `promise_tracking.py` | JWT *(was Public)* | `PromiseStatusRequest {promise_id: int\|str, status: "Pending"\|"Fulfilled"\|"Missed"}` | `{"success": true, "message": str, "promise_id": int\|str, "customer_id": str, "order_id": str, "status": str}` | `200`, `400`, `401`, `404`, `500` | `400` invalid status, `404` promise not found | **Merge & Adapt** (`Missed` maps to `Failed` in `Commitment`, retains outcome in Hindsight) |
| `GET` | `/promise/history` | `promise_tracking.py` | JWT *(was Public)* | Query: `customer_id: str` | `{"success": true, "customer_id": str, "total_promises": int, "promises": list}` | `200`, `401`, `500` | `401` unauthorized | **Merge & Adapt** to query SQLAlchemy `Commitment` |

---

## 6. AI Support, Memory, Lessons & Recommendations APIs

### 6.1 AI Support & Personalized Responses
| Method | URL | Source | Auth | Request Schema | Response Schema | Status Codes | Error Cases | Target Disposition |
|---|---|---|---|---|---|---|---|---|
| `POST` | `/api/ai/support` | Integration BE | JWT *(was Public)* | `AISupportRequest {customer_id: int\|str, message: str(1..5000)}` | `AISupportResponse {customer_id, customer_name, customer_message, ai_response}` | `200`, `400`, `401`, `404`, `422`, `503` | `400` invalid input, `404` customer missing, `503` Groq unavailable | **Keep + Alias** at `POST /api/v1/ai/support` |
| `POST` | `/customer/personalized-response` | `promise_tracking.py` | JWT *(was Public)* | `CustomerMessageRequest {customer_id: str, message: str}` | `{"success": true, "customer_id": str, "customer_message": str, "verified_promises": list, "personalized_response": str}` | `200`, `401`, `404`, `503` | `404` customer missing, `503` Hindsight unavailable | **Merge & Adapt** using SQLAlchemy `Commitment` + unified `HindsightService` |
| `GET` | `/customer/insights` | `promise_tracking.py` | JWT *(was Public)* | Query: `customer_id: str` | `{"success": true, "customer_id": str, "total_promises": int, "promise_history": list, "verified_promise_summary": list, "learning_insights": str}` | `200`, `401`, `503` | `503` Hindsight unavailable | **Merge & Adapt** |

### 6.2 Customer Memory (SQLite Index + Hindsight Cloud)
| Method | URL | Source | Auth | Request Schema | Response Schema | Status Codes | Error Cases | Target Disposition |
|---|---|---|---|---|---|---|---|---|
| `GET` | `/api/v1/memories` | Frontend BE | JWT | Query: `customer_id?: str` | `list[MemoryOut]` | `200`, `401` | `401` unauthorized | **Canonical** |
| `POST` | `/api/v1/memories/retain/{commitment_id}` | Frontend BE | JWT | Path: `commitment_id: str` | `MemoryOut` | `201`, `401`, `404`, `409` | `404` commitment missing, `409` unverified or already retained | **Canonical** (also retains into Hindsight Cloud when configured) |
| `GET` | `/api/v1/memories/recall` | Frontend BE | JWT | Query: `category: str = "Delivery Delay"`, `department?: str`, `customer_id?: str`, `query?: str` | `list[MemoryRecallOut]` (SQLite matches enriched with Hindsight semantic hits when configured) | `200`, `401` | `401` unauthorized | **Canonical** |
| `POST` | `/memory/retain` | `promise_memory.py` | JWT *(was Public)* | `MemoryRequest {content: str, customer_id: str, context: str = "Customer interaction"}` | `{"success": true, "message": str, "customer_id": str}` | `200`, `401`, `503` | `503` Hindsight unavailable | **Merge & Adapt** using unified `HindsightService` |
| `GET` | `/memory/recall` | `promise_memory.py` | JWT *(was Public)* | Query: `query: str, customer_id: str` | `{"success": true, "customer_id": str, "memories": list[str]}` | `200`, `401`, `503` | `503` Hindsight unavailable | **Merge & Adapt** |
| `GET` | `/memory/reflect` | `promise_memory.py` | JWT *(was Public)* | Query: `query: str, customer_id: str` | `{"success": true, "customer_id": str, "verified_promises": list, "reflection": str}` | `200`, `401`, `503` | `503` Hindsight unavailable | **Merge & Adapt** using SQLAlchemy `Commitment` |

### 6.3 Lessons, Resolutions & Recommendations
| Method | URL | Source | Auth | Request Schema | Response Schema | Status Codes | Error Cases | Target Disposition |
|---|---|---|---|---|---|---|---|---|
| `GET` | `/api/v1/lessons` | Frontend BE | JWT | None | `list[LessonOut]` | `200`, `401` | `401` unauthorized | **Canonical** |
| `POST` | `/api/v1/lessons` | Frontend BE | JWT | `LessonCreate {title, observation, supporting_memory_ids: list[str], pattern: "Successful"\|"Failed"\|"Mixed", improvement}` | `LessonOut` | `201`, `401`, `422` | `422` validation error | **Canonical** |
| `POST` | `/api/resolutions/` | Integration BE | JWT | `ResolutionCreate {ticket_id, problem_category, action_taken, outcome?, success?, lessons_learned?}` | `ResolutionResponse` | `201`, `401`, `404`, `422` | `404` ticket missing | Keep + expose at `/api/v1/resolutions` |
| `GET` | `/api/resolutions/` | Integration BE | JWT | None | `list[ResolutionResponse]` | `200`, `401` | `401` unauthorized | Keep |
| `GET` | `/api/resolutions/{resolution_id}` | Integration BE | JWT | Path: `resolution_id: int` | `ResolutionResponse` | `200`, `401`, `404` | `404` not found | Keep |
| `POST` | `/api/v1/recommendations` | Frontend BE | JWT | `RecommendationRequest {customer_id, category, issue}` | `{suggested_action, reason, supporting_memories: list[str], successful_memory, failed_memory, confidence: int, human_approval_required: true}` | `200`, `401`, `422` | `422` invalid fields | **Canonical** (enriched with Hindsight/Groq when configured) |
| `POST` | `/api/v1/recommendations/approve` | Frontend BE | JWT | `ApprovalRequest {approved: bool, suggested_action, customer_id?, order_id?, owner?, department?, deadline?}` | `{approved: bool, commitment: CommitmentOut \| null}` | `200`, `401`, `422` | `422` missing required fields when `approved=true` | **Canonical** |

---

## 7. Analytics, Audit, Notifications & Settings APIs

| Method | URL | Source | Auth | Request Schema | Response Schema | Status Codes | Error Cases | Target Disposition |
|---|---|---|---|---|---|---|---|---|
| `GET` | `/api/v1/analytics/overview` | Frontend BE | JWT | None | `{totalCommitments, fulfilled, pending, failed, overdue, activeTickets, successRate, memoryCount}` | `200`, `401` | `401` unauthorized | **Canonical** (extend with department breakdown for `OperationalInsightsPage`) |
| `GET` | `/api/v1/activities` | Frontend BE | JWT | None | `list[ActivityOut]` | `200`, `401` | `401` unauthorized | **Canonical** |
| `GET` | `/api/v1/notifications` | Frontend BE | JWT | None | `list[NotificationOut]` | `200`, `401` | `401` unauthorized | **Canonical** |
| `GET` | `/api/v1/settings/preferences` | Frontend BE | JWT | None | `PreferenceOut {display_name, role, email, notifications, weekly_summary}` | `200`, `401` | `401` unauthorized | **Canonical** |
| `PUT` | `/api/v1/settings/preferences` | Frontend BE | JWT | `PreferenceUpdate {display_name?, role?, email?, notifications?, weekly_summary?}` | `PreferenceOut` | `200`, `401`, `422` | `422` invalid email | **Canonical** |
| `POST` | `/api/audit/` | Integration BE | JWT | `AuditCreate {entity_type, entity_id, action, description?, actor?, details?}` | `AuditResponse` | `201`, `401`, `422` | `422` validation error | Keep + expose read-only at `GET /api/v1/audit` |
| `GET` | `/api/audit/` | Integration BE | JWT | None | `list[AuditResponse]` (newest first) | `200`, `401` | `401` unauthorized | Keep |
| `GET` | `/api/audit/{audit_id}` | Integration BE | JWT | Path: `audit_id: int` | `AuditResponse` | `200`, `401`, `404` | `404` not found | Keep |

---

## 8. Impact of Endpoint Changes / Compatibility Policy

- **Zero Endpoint Deletions:** Every endpoint from `promise-keeper-integration/backend`, `frontend/backend`, and `origin/feature/promise-memory-routes` (`PromiseKeeperAI`) is retained in the unified FastAPI app.
- **Security Upgrade Impact:** Endpoints previously unauthenticated in `promise-keeper-integration/backend` (`/api/*`) and `origin/feature/promise-memory-routes` (`/promise/*`, `/memory/*`, `/customer/*`) will require `Authorization: Bearer <token>` (except `/`, `/health`, `/api/v1/health`, `/api/v1/auth/register`, `/api/v1/auth/login`). Any existing test script or CLI caller must authenticate via `/api/v1/auth/login` or invoke the internal Python service directly in tests.
- **Status Code Normalization:** `PromiseKeeperAI`'s `PUT /promise/status` maps `"Missed"` → `"Failed"` on the canonical `Commitment` model while preserving `"Missed"` in its response message for backward compatibility.
