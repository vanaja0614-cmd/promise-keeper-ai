# PromiseKeeper AI — Unified System Architecture (Phase 3)

**Role:** Principal Application Architect  
**Date:** 2026-12-19  
**Target State:** Single integrated React + FastAPI + SQLAlchemy + Groq + Hindsight platform preserving all four team members' functional capabilities without breaking existing workflows.

---

## 1. High-Level System Architecture

```mermaid
flowchart LR
    User["Support Agent / Admin Browser"] --> FE["React + TypeScript SPA (frontend/frontend, :5173)"]
    CLI["Optional CLI Runner (support_agent.py)"] -->|"HTTP / Service Adapter"| API

    subgraph BE["Primary FastAPI Backend (promise-keeper-integration/backend, :8000)"]
        direction TB
        MW["Middleware: CORS Allowlist + SlowAPI Limiter + Global Error Handler"]
        AUTH["Auth Guard: PyJWT HS256 + bcrypt + RBAC"]
        R_V1["Primary Routers (/api/v1/*)"]
        R_LEGACY["Compatibility Routers (/api/*, /promise/*, /memory/*, /customer/*)"]
        SVC["Domain Services Layer"]
        CFG["Centralized Config (app/core/config.py)"]

        MW --> AUTH
        AUTH --> R_V1
        AUTH --> R_LEGACY
        R_V1 --> SVC
        R_LEGACY --> SVC
        CFG -.-> SVC
        CFG -.-> AUTH
    end

    FE -->|"HTTPS + Bearer JWT"| MW
    SVC -->|"SQLAlchemy 2 + Alembic"| DB[("Primary Relational DB: SQLite dev / PostgreSQL prod")]
    SVC -->|"HTTPS (Backend Only)"| GROQ["Groq LLM API (openai/gpt-oss-120b)"]
    SVC -->|"HTTPS (Backend Only)"| HIND["Hindsight Cloud (Bank + customer:CODE tags)"]
```

---

## 2. Core Architectural Pillars (1–12)

### 2.1 Primary React Frontend (`frontend/frontend/`)
- **Owner:** React 19 + TypeScript + Vite 8 application in [`frontend/frontend/`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/package.json).
- **Responsibilities:** Presentation, client routing (`AppRoutes.tsx`), JWT session management (`AuthContext`), human-in-the-loop approval UI, and API consumption via [`src/services/api.ts`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/src/services/api.ts).
- **Security Boundary:** Zero LLM/memory secrets in browser code (`VITE_API_BASE_URL`, `VITE_API_TIMEOUT_MS`, `VITE_API_MODE` only). All AI and memory actions route through authenticated FastAPI endpoints.
- **UI Consolidation:** Active pages (`AllPages.tsx`, `WorkflowPages.tsx`, `LoginSettings.tsx`) remain the live UI during integration; 0-byte placeholder stubs will be populated or pruned only after functional parity is verified.

### 2.2 Primary FastAPI Backend (`promise-keeper-integration/backend/`)
- **Canonical Server:** [`promise-keeper-integration/backend/app/main.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/main.py) becomes the **single authoritative FastAPI backend** (port `8000`).
- **Consolidated Capabilities:**
  - **Core Domain & AI (`incuxaiwork`):** Relational ORM models, automated refund/date verification, audit trail, `customer_context_service`, `support_ai_service`, `groq_service`.
  - **Auth, UI & Operational APIs (`frontend/backend/`):** JWT + bcrypt auth, SlowAPI rate limiting, CORS, `Message`, `Verification`, `Memory`, `Lesson`, `Activity`, `Notification`, `Preference`, `analytics/overview`, `recommendations`, and `/api/v1/*` contract.
  - **Promise Tracking & Memory Reflection (`Parimi.Venkata Pranathi` — `origin/feature/promise-memory-routes` / `PromiseKeeperAI`):** Overdue check (`/promise/check`), status outcome learning (`/promise/status`), and Hindsight reflection endpoints (`/memory/reflect`, `/customer/insights`, `/customer/personalized-response`).
  - **Conversational Agent Flow (`Member 2` — `support_agent.py`):** Preserved inside `SupportAIService` (`recall → Groq → safety filter → retain`) while `support_agent.py` becomes a thin CLI adapter calling the backend or shared service.

### 2.3 Internal Service Boundaries

```mermaid
flowchart TD
    Routes["API Routers (HTTP Validation, Auth, Status Codes)"] --> Services["Domain Services"]

    subgraph Services["Domain Services (Business Rules & Orchestration)"]
        AuthSvc["AuthService (JWT, bcrypt, User/Preference)"]
        SupportSvc["SupportAIService (Context + Recall + Groq + Safety + Retain + Audit)"]
        ContextSvc["CustomerContextService (Authoritative SQLite/PG Snapshot)"]
        VerifySvc["VerificationService (Refund/Order Evidence + Overdue Rules + Audit)"]
        MemSvc["MemoryService (Unified Hindsight + Operational Memory/Lesson Sync)"]
        RecSvc["RecommendationService (Recall + Reflection + Human Approval Gate)"]
    end

    Services --> ORM["SQLAlchemy Repositories / Models (models.py)"]
    SupportSvc --> GroqClient["GroqClient (Lazy Singleton + Timeout/Fallback)"]
    MemSvc --> HindClient["HindsightClient (Lazy Singleton + Tag Isolation)"]
    RecSvc --> GroqClient
    RecSvc --> HindClient
```

**Boundary Rules:**
- **Routers (`app/routes/`)** handle only HTTP parsing, Pydantic schema validation, `Depends(get_current_user)`, `Depends(get_db)`, and HTTP error mapping. No raw SQL or external SDK calls inside routers.
- **Services (`app/services/`)** enforce business rules (e.g., commitment verification cannot invent fulfillment dates; recommendation approval requires explicit `approved=True`; relational DB is always authoritative over Hindsight memories).
- **External Clients (`groq_service.py`, `hindsight_service.py`)** encapsulate third-party SDK lifecycles with lazy initialization and graceful degradation.

### 2.4 Database Ownership & ID Unification
- **Single Owner:** Primary FastAPI backend (`app/database.py`, `app/models.py`, Alembic) owns the single database (`sqlite:///./promisekeeper.db` for local dev, PostgreSQL via `DATABASE_URL` for production).
- **Retired Stores:** Raw `sqlite3` `promises.db` (`promise_db.py`) and duplicate `frontend/backend/promisekeeper.db` are consolidated into the unified SQLAlchemy schema.
- **ID Reconciliation Strategy (Smallest Safe Change):**
  - Keep **integer primary keys (`id: int`)** for internal foreign keys and existing `/api/*` compatibility.
  - Add a unique indexed string **`public_id: str`** (e.g., `C-1042`, `ORD-88213`, `TKT-5001`, `COM-241`, `REF-301`, `MEM-0871`, `LES-001`) on core tables.
  - Provide a shared resolver `resolve_by_id_or_code(model, value)` so `/api/customers/1` and `/api/v1/customers/C-1042` and `/promise/check?customer_id=C-1042` all resolve cleanly to the **same customer row**.

```mermaid
erDiagram
    USERS ||--o| PREFERENCES : has
    CUSTOMERS ||--o{ ORDERS : places
    CUSTOMERS ||--o{ REFUNDS : requests
    ORDERS ||--o{ REFUNDS : has
    CUSTOMERS ||--o{ TICKETS : opens
    ORDERS ||--o{ TICKETS : relates_to
    TICKETS ||--o{ MESSAGES : contains
    CUSTOMERS ||--o{ COMMITMENTS : owns
    TICKETS ||--o{ COMMITMENTS : generates
    REFUNDS ||--o{ COMMITMENTS : evidences
    COMMITMENTS ||--o{ VERIFICATIONS : audited_by
    TICKETS ||--o{ RESOLUTION_RECORDS : resolved_by
    CUSTOMERS ||--o{ MEMORIES : retains
    COMMITMENTS ||--o| MEMORIES : produces
    MEMORIES }o--o{ LESSONS : informs
```

### 2.5 Customer Support API
- Combines ticket conversation threads (`GET/POST /api/v1/tickets/{id}/messages`), grounded AI drafting (`POST /api/ai/support` and `/api/v1/ai/support`), personalized Hindsight-backed responses (`POST /customer/personalized-response`), and AI recommendations (`POST /api/v1/recommendations`, `POST /api/v1/recommendations/approve`).
- **Human-in-the-Loop Rule:** AI endpoints generate *draft replies* and *suggested actions*; creating an actual commitment from a recommendation requires explicit agent confirmation (`approved=True`).

### 2.6 Customer Memory API (Hindsight + Operational Index)
- **Unified Hindsight Bank Strategy:** One configurable bank (`HINDSIGHT_BANK_ID`, default `promisekeeper-customers`), strictly isolated per customer via canonical tag `tags=[f"customer:{customer.public_id}"]` and `tags_match="all_strict"`.
- **Two-Layer Memory:**
  1. **Semantic Memory (Hindsight Cloud):** `retain`, `recall`, `reflect` for conversational context and pattern synthesis.
  2. **Structured Operational Memory (SQLite/PG `memories` & `lessons` tables):** Indexed outcomes linked to verified `Commitment` IDs (`MEM-COM-241`), powering fast UI listing, category/department filtering (`GET /api/v1/memories/recall`), and auditability even if Hindsight Cloud is offline.

### 2.7 Orders and Refunds APIs
- Unifies `Order` (preserving UI fields `items`, `tracking`, `payment_status`, `refund_status`, `replacement_status`) with the dedicated `Refund` table (`amount`, `reason`, `status`, `initiated_at`, `completed_at`, `transaction_reference`) from the integration backend.
- Updating a `Refund` status (`completed` + `completed_at`) automatically supplies authoritative evidence to `VerificationService` and synchronizes `Order.refund_status`.

### 2.8 Support Ticket API
- Preserves `/api/tickets/*` and `/api/v1/tickets/*`, adding the `Message` thread model (`GET/POST /api/v1/tickets/{id}/messages`) to the canonical backend and maintaining background Hindsight retention on ticket creation.

### 2.9 Commitment Verification API
- Consolidates all three commitment/promise flows onto the unified `Commitment` + `Verification` + `AuditRecord` tables:
  1. **Automated Evidence Check** (from `incuxaiwork`): checks linked `Refund` (`status == "completed"` and `completed_at is not None`) and deadline (`due_date`) to set `verified`/`failed`/`unverified`.
  2. **Overdue Check** (from `Pranathi` `/promise/check`): splits `Pending`/`In Progress` commitments into `overdue` vs `upcoming`.
  3. **Agent-Submitted Evidence Check** (from `frontend/backend` `/api/v1/commitments/{id}/verify`): records source, evidence text, and result (`Fulfilled`/`Failed`/`Insufficient Evidence`) into `Verification` + `AuditRecord` + `Activity` tables.

### 2.10 Authentication and Authorization Flow

```mermaid
sequenceDiagram
    participant UI as React Frontend
    participant API as FastAPI Auth Guard
    participant Limiter as SlowAPI Limiter
    participant DB as SQLite/PG Users

    UI->>API: POST /api/v1/auth/login (email, password)
    API->>Limiter: Check 5/min IP rate limit
    Limiter-->>API: Allowed
    API->>DB: Lookup User by email
    DB-->>API: User + bcrypt hash
    API->>API: verify_password() + create_access_token(HS256)
    API-->>UI: 200 OK {access_token, user}
    UI->>API: GET /api/v1/commitments (Authorization: Bearer token)
    API->>API: get_current_user() decode JWT
    API-->>UI: 200 OK (Protected Data)
```

- **Protected Routes:** All `/api/v1/*` and `/api/*` and `/promise/*`, `/memory/*`, `/customer/*` business endpoints require `Depends(get_current_user)` once unified.
- **Public Routes:** Only `/`, `/health`, `/api/v1/health`, `/api/v1/auth/register`, and `/api/v1/auth/login` are public.
- **Admin-Only Routes:** Destructive customer/order deletes and system diagnostics (`/database/tables`, `/health/database`) require `Depends(require_admin)`.

### 2.11 Groq and Hindsight Service Communication
- **Lazy Singleton Pattern:** Clients are initialized on first request via `get_groq_client()` and `get_hindsight_client()` — never at import time.
- **Startup Independence:** The backend boots and passes `/api/v1/health` even when `GROQ_API_KEY` or `HINDSIGHT_API_KEY` is unconfigured; `/api/v1/health` dynamically reports `"ai": "configured" | "not_configured"` and `"hindsight": "configured" | "not_configured"`.
- **Fail-Safe Grounding:** If Hindsight fails during `/api/ai/support`, `SupportAIService` logs the failure and falls back to **verified SQLite/PG database context only** (`CustomerContextService`). If Groq fails or is unconfigured, the endpoint returns `503 Service Unavailable` without fabricating a reply.

### 2.12 Centralized Configuration and Error Handling
- **`app/core/config.py`:** Single `Settings` dataclass/Pydantic-Settings object reading `.env` once:
  - Enforces non-default `JWT_SECRET` when `ENV != "development"` / `"test"`.
  - Standardizes `HINDSIGHT_BASE_URL` (supporting `HINDSIGHT_API_URL` as a deprecated fallback alias).
- **`app/core/errors.py`:** Registers global FastAPI exception handlers:
  - Logs full exception details via Python `logging` (with secrets redacted).
  - Returns clean, uniform JSON (`{"detail": "...", "code": "..."}`) without exposing `str(error)` internals on `500` responses.

---

## 3. Member Conflict Resolutions (Smallest Safe Changes)

| Conflict Area | Conflicting Implementations | Smallest Safe Resolution |
|---|---|---|
| **Two Backends** | `promise-keeper-integration/backend` (`/api/*`) vs `frontend/backend` (`/api/v1/*`) | Keep `promise-keeper-integration/backend` as primary; mount `/api/v1/*` routers alongside `/api/*` compatibility aliases so neither existing scripts nor React UI break. |
| **ID Types** | Integer PKs (`1`) vs String PKs (`C-1042`, `COM-241`) vs Promise int PKs | Retain integer PK `id` internally + add unique `public_id` string column (`C-1042`, etc.); use a shared `resolve_entity()` lookup supporting both. |
| **Raw `promises.db` vs SQLAlchemy** | `PromiseKeeperAI` raw `sqlite3` `promises` table vs `Commitment` model | Rewire `promise_tracking.py` to query/update the SQLAlchemy `Commitment` model (`status` mapping: `Pending`↔`pending`, `Fulfilled`↔`completed`, `Missed`↔`failed`). |
| **3 Hindsight Banks** | `promisekeeper-customer-{id}` vs `promise-keeper-support` (`user:{id}`) vs `promisekeeper-memory` (`customer:{id}`) | Standardize on `HINDSIGHT_BANK_ID` (`promisekeeper-customers`) + `tags=[f"customer:{public_id}"]` (`all_strict`) in `hindsight_service.py`; adapt `support_agent.py` to use the unified client. |
| **Status Vocabulary** | `pending/completed/failed` vs `Pending/In Progress/Fulfilled/Failed/Overdue/Insufficient Evidence` | Store canonical Title-Case statuses (`Pending`, `In Progress`, `Fulfilled`, `Failed`, `Overdue`, `Insufficient Evidence`) with case-insensitive normalization at the `/api/*` & `/promise/*` boundary. |
| **Auth Gap** | `frontend/backend` has JWT + bcrypt; integration backend & `PromiseKeeperAI` have none | Import `security.py` into `app/core/security.py` and attach `Depends(get_current_user)` across all routers (with optional `AUTH_REQUIRED` flag only for local legacy CLI test scripts if explicitly enabled in dev). |
