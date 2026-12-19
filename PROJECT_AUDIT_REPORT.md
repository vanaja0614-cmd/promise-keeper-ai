# PromiseKeeper AI — Phase 1 Project Audit Report

**Audit Date:** 2026-12-19  
**Role:** Senior Software Integration Architect & Technical Lead  
**Workspace Root:** `c:\Users\mouni\Downloads\Customer-support-agent`  
**Audit Scope:** Full read-only inspection of all subprojects, source code, dependencies, database schemas, API routes, frontend pages, tests, Git history, and startup procedures. No existing code or shared files were modified during this audit.

---

## 1. Executive Summary

The workspace currently contains **five separate top-level directories** representing parallel and partially merged work across team members, rather than a single integrated application:

1. [`promisekeeper/`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promisekeeper/README.md) — Initial FastAPI + SQLAlchemy backend (`da2bf0f`), including local `promisekeeper.db` and `.env`.
2. [`promise-keeper-integration/`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/README.md) — Git integration repository (`origin`: `https://github.com/24nn1a4456-ai/promise-keeper.git`). `main` combines the base backend (`backend/`) with Member 2's CLI script (`support_agent.py`, `setup_memory.py`) at the repository root. A second feature branch (`origin/feature/promise-memory-routes`) remains **unmerged**.
3. [`customer-support-agent/`](file:///c:/Users/mouni/Downloads/Customer-support-agent/customer-support-agent/support_agent.py) — Member 2's standalone CLI support agent folder (`setup_memory.py`, `support_agent.py`, `requirements.txt`, `.env`, `venv/`). Source files are identical to the root files merged into `promise-keeper-integration/`.
4. [`PromiseKeeperAI/`](file:///c:/Users/mouni/Downloads/Customer-support-agent/PromiseKeeperAI/backend/main.py) — Standalone FastAPI + raw `sqlite3` prototype (`promises.db`, `promise_db.py`, `memory/hindsight_service.py`), refactored into the unmerged branch `origin/feature/promise-memory-routes`.
5. [`frontend/`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/README.md) — Contains **two** subprojects:
   - [`frontend/frontend/`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/package.json) — React 19 + TypeScript + Vite 8 web UI (with pre-built `dist/`, no local `node_modules/`).
   - [`frontend/backend/`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/backend/main.py) — A **separate, third FastAPI backend** built specifically for the frontend's `/api/v1/*` contract, featuring JWT authentication, bcrypt, SlowAPI rate limiting, synthetic demo data seeding, and local SQLite persistence, **without** Groq or Hindsight integrations.

**Key Finding:** The React frontend (`frontend/frontend/`) and its companion backend (`frontend/backend/`) use a completely different data model, ID scheme (`C-1042` string IDs), and API contract (`/api/v1/*`) than the core integration backend (`promise-keeper-integration/backend/`, integer IDs, `/api/*`, Groq + Hindsight) and the unmerged promise-memory prototype (`PromiseKeeperAI/` / `origin/feature/promise-memory-routes`). As a result, the team's AI, Hindsight memory, and relational backend modules are currently **disconnected** from the frontend UI.

---

## 2. Directory & Architecture Inventory

| Directory | Purpose | Stack | Database | Git Repo / Branch |
|---|---|---|---|---|
| `promisekeeper/` | Core FastAPI backend + local DB & env | FastAPI, SQLAlchemy, Groq, Hindsight | SQLite `promisekeeper.db` (7 tables, populated) | `main` (`da2bf0f`) |
| `promise-keeper-integration/` | Team Git integration repo | FastAPI + root CLI agent | No `.db` file present (`promisekeeper.db` configured) | `main` (`1a12fa5`), unmerged `origin/feature/promise-memory-routes` (`f07c817`) |
| `customer-support-agent/` | Standalone CLI agent (Member 2) | Python CLI, Groq, Hindsight | None (Hindsight Cloud only) | None |
| `PromiseKeeperAI/` | Standalone promise/memory prototype | FastAPI, raw `sqlite3`, Hindsight | SQLite `promises.db` (1 `promises` table, 2 rows) | None |
| `frontend/frontend/` | Web dashboard SPA | React 19, TS, Vite 8, React Router 7, Lucide | `localStorage` in demo mode | None |
| `frontend/backend/` | Frontend-aligned FastAPI API | FastAPI, SQLAlchemy 2, PyJWT, bcrypt, SlowAPI, Alembic | SQLite `promisekeeper.db` (12 tables, schema only; not yet created on disk) | None |

---

## 3. Core Module Audit

### 3.1 Frontend (`frontend/frontend/`)
- **Framework:** React `^19.3.1`, TypeScript `^7.1.2`, Vite `^8.4.4`, `react-router-dom` `^7.18.8`, `lucide-react` `^1.94.0` ([package.json](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/package.json)).
- **Consolidated vs. Empty Files:** Out of 68 files in `frontend/frontend/src/`, **46 files are 0-byte empty placeholders** (including all files under `components/analytics/`, `components/commitments/`, `components/common/`, `components/dashboard/`, `components/memory/`, `components/support/`, `data/mock*.ts`, `types/*.ts`, `context/AuthContext.tsx`, `hooks/useTheme.ts`, and 10 individual page files like `Dashboard.tsx`, `Commitments.tsx`, etc.).
- **Actual Working Implementation:** Lives entirely inside:
  - [`PromiseKeeperContext.tsx`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/src/context/PromiseKeeperContext.tsx) (state, synthetic seed data, `localStorage` persistence, and optional `/api/v1/*` calls when `VITE_API_MODE=backend`)
  - [`AllPages.tsx`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/src/pages/AllPages.tsx)
  - [`WorkflowPages.tsx`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/src/pages/WorkflowPages.tsx)
  - [`LoginSettings.tsx`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/src/pages/LoginSettings.tsx)
  - [`api.ts`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/src/services/api.ts)
  - Layout components: `DashboardLayout.tsx`, `Header.tsx`, `PageHeader.tsx`, `Sidebar.tsx`.

### 3.2 FastAPI Backends (Three Competing Implementations)
1. **Integration Backend ([`promise-keeper-integration/backend/app/main.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/main.py)):**
   - Modular router architecture under `/api/*` (`customers`, `orders`, `refunds`, `tickets`, `commitments`, `resolutions`, `audit`, `ai_support`).
   - Uses integer primary keys and strict foreign keys across 7 SQLAlchemy tables.
   - Integrates Groq (`openai/gpt-oss-120b`) and Hindsight (`promisekeeper-customer-{id}` per-customer banks).
   - **No authentication, no CORS middleware, no rate limiting.**
2. **Frontend Companion Backend ([`frontend/backend/main.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/backend/main.py)):**
   - Single-file FastAPI app under `/api/v1/*`.
   - Uses string primary keys (`C-1042`, `ORD-88213`, `TKT-5001`, `COM-241`, `MEM-0871`, `LES-001`).
   - Implements JWT bearer authentication (`PyJWT`), bcrypt password hashing, SlowAPI login rate-limiting (`5/minute`), CORS, and auto-seeding (`seed.py`).
   - **Does NOT call Groq or Hindsight** (`GET /api/v1/health` explicitly reports `"ai": "not_configured", "hindsight": "not_configured"`). Memory retain/recall, lessons, and recommendations are deterministic SQLite queries.
3. **Promise & Hindsight Prototype ([`PromiseKeeperAI/backend/main.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/PromiseKeeperAI/backend/main.py) & unmerged `origin/feature/promise-memory-routes`):**
   - Uses raw `sqlite3` (`promise_db.py`) with a single `promises` table and a shared Hindsight bank (`promisekeeper-memory`) tagged by `customer:{customer_id}`.
   - Provides `/promise/track`, `/promise/check`, `/promise/status`, `/promise/history`, `/memory/retain`, `/memory/recall`, `/memory/reflect`, `/customer/insights`, `/customer/personalized-response`.

### 3.3 AI Services & Customer Memory
- **Core Backend AI ([`support_ai_service.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/services/support_ai_service.py), [`groq_service.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/services/groq_service.py), [`customer_context_service.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/services/customer_context_service.py)):**
  - Pulls verified SQLite context (customer, orders, refunds, tickets, commitments), recalls customer-specific Hindsight memory, enforces 12 system-prompt grounding rules, calls Groq (`openai/gpt-oss-120b`, temperature `0.1`), runs `apply_response_safety()` phrase filtering, retains conversation in Hindsight, and logs an `AuditRecord`.
- **Member 2 CLI Agent ([`support_agent.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/customer-support-agent/support_agent.py)):**
  - Standalone interactive `input()` CLI script. Uses Hindsight shared bank `"promise-keeper-support"` with `tags=[f"user:{customer_id}"]` (`tags_match="any_strict"`) and Groq `openai/gpt-oss-120b`. Not connected to any database or FastAPI route.
- **Pranathi's Hindsight Reflection Service ([`promise_hindsight_service.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/PromiseKeeperAI/backend/memory/hindsight_service.py)):**
  - Uses Hindsight `retain`, `recall`, and `reflect` (which internally uses Hindsight's LLM reflection) anchored with SQLite `promises` rows, on shared bank `"promisekeeper-memory"` (or `HINDSIGHT_BANK_ID`) with `tags=[f"customer:{customer_id}"]` (`tags_match="all_strict"`).

### 3.4 Database Models
- **Integration Backend (`promisekeeper/backend/app/models.py`):** 7 tables — `customers`, `orders`, `refunds`, `tickets`, `commitments`, `resolution_records`, `audit_records`. Verified `promisekeeper.db` contains: `customers` (2), `orders` (2), `refunds` (1), `tickets` (3), `commitments` (1), `resolution_records` (1), `audit_records` (2).
- **Frontend Backend (`frontend/backend/models.py`):** 12 tables — `users`, `customers`, `orders`, `tickets`, `messages`, `commitments`, `verifications`, `memories`, `lessons`, `activities`, `notifications`, `preferences`. Notice: **no `refunds` table** (refund status is a column on `orders`), **no `audit_records` table** (uses `activities` and `verifications`), **no `resolution_records` table**. Alembic migration `712f9b619c44_initial_schema.py` has empty `pass` functions.
- **Promise Prototype (`PromiseKeeperAI/backend/promise_db.py`):** 1 table — `promises` (`id`, `customer_id`, `order_id`, `promise_description`, `promised_by`, `status`, `created_at`, `status_updated_at`). Verified `promises.db` contains 2 rows.

---

## 4. Complete Inventory of Existing API Endpoints

### 4.1 Integration Backend (`promise-keeper-integration/backend/app/main.py` — Port 8000, No Auth)

| Method | Path | Handler File | Purpose |
|---|---|---|---|
| `GET` | `/` | `app/main.py` | Root status message |
| `GET` | `/health` | `app/main.py` | Application health |
| `GET` | `/health/database` | `app/main.py` | Executes `SELECT 1` DB check |
| `GET` | `/database/tables` | `app/main.py` | Lists SQLAlchemy table names |
| `POST` | `/api/customers/` | `routes/customers.py` | Create customer |
| `GET` | `/api/customers/` | `routes/customers.py` | List customers |
| `GET` | `/api/customers/{customer_id}` | `routes/customers.py` | Get customer by int ID |
| `PUT` | `/api/customers/{customer_id}` | `routes/customers.py` | Update customer |
| `DELETE` | `/api/customers/{customer_id}` | `routes/customers.py` | Delete customer (blocked if related records exist) |
| `POST` | `/api/orders/` | `routes/orders.py` | Create order |
| `GET` | `/api/orders/` | `routes/orders.py` | List orders |
| `GET` | `/api/orders/{order_id}` | `routes/orders.py` | Get order |
| `PUT` | `/api/orders/{order_id}` | `routes/orders.py` | Update order |
| `DELETE` | `/api/orders/{order_id}` | `routes/orders.py` | Delete order |
| `POST` | `/api/refunds/` | `routes/refunds.py` | Create refund |
| `GET` | `/api/refunds/` | `routes/refunds.py` | List refunds |
| `GET` | `/api/refunds/{refund_id}` | `routes/refunds.py` | Get refund |
| `PUT` | `/api/refunds/{refund_id}` | `routes/refunds.py` | Update refund status/ref |
| `POST` | `/api/tickets/` | `routes/tickets.py` | Create ticket + background Hindsight `retain_memory` |
| `GET` | `/api/tickets/` | `routes/tickets.py` | List tickets |
| `GET` | `/api/tickets/{ticket_id}` | `routes/tickets.py` | Get ticket |
| `PUT` | `/api/tickets/{ticket_id}` | `routes/tickets.py` | Update ticket |
| `POST` | `/api/commitments/` | `routes/commitments.py` | Create commitment + audit record |
| `GET` | `/api/commitments/` | `routes/commitments.py` | List commitments |
| `GET` | `/api/commitments/{commitment_id}` | `routes/commitments.py` | Get commitment |
| `PUT` | `/api/commitments/{commitment_id}` | `routes/commitments.py` | Update commitment + audit record |
| `POST` | `/api/commitments/{commitment_id}/verify` | `routes/commitments.py` | Verify against linked `Refund` completion & `due_date` + audit record |
| `POST` | `/api/resolutions/` | `routes/resolutions.py` | Create resolution record |
| `GET` | `/api/resolutions/` | `routes/resolutions.py` | List resolution records |
| `GET` | `/api/resolutions/{resolution_id}` | `routes/resolutions.py` | Get resolution record |
| `POST` | `/api/audit/` | `routes/audit.py` | Create audit record |
| `GET` | `/api/audit/` | `routes/audit.py` | List audit records (newest first) |
| `GET` | `/api/audit/{audit_id}` | `routes/audit.py` | Get audit record |
| `POST` | `/api/ai/support` | `routes/ai_support.py` | Grounded AI support response (DB context + Hindsight recall + Groq + Hindsight retain + Audit) |

### 4.2 Unmerged Branch `origin/feature/promise-memory-routes` & `PromiseKeeperAI/backend/main.py` (No Auth)

| Method | Path | Handler File | Purpose |
|---|---|---|---|
| `GET` | `/` | `PromiseKeeperAI/backend/main.py` | Home health check (not in branch `promise_memory.py`) |
| `POST` | `/memory/retain` | `promise_memory.py` | Store memory in Hindsight (`customer:{id}`) |
| `GET` | `/memory/recall` | `promise_memory.py` | Recall Hindsight memories by query + `customer_id` |
| `GET` | `/memory/reflect` | `promise_memory.py` | Reflect on Hindsight memories + SQLite `promises` |
| `POST` | `/promise/track` | `promise_tracking.py` | Insert into `promises` table + retain in Hindsight |
| `GET` | `/promise/check` | `promise_tracking.py` | Split `Pending` promises into `overdue` and `upcoming` |
| `PUT` | `/promise/status` | `promise_tracking.py` | Update promise status (`Pending`/`Fulfilled`/`Missed`) + retain outcome |
| `GET` | `/promise/history` | `promise_tracking.py` | List customer's `promises` rows |
| `GET` | `/customer/insights` | `promise_tracking.py` | Verified promise summary + Hindsight pattern reflection |
| `POST` | `/customer/personalized-response` | `promise_tracking.py` | Retain message + Hindsight `reflect` personalized reply |

### 4.3 Frontend Companion Backend (`frontend/backend/main.py` — Port 8000, JWT Required Except Health/Auth)

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/health` | Public | Returns health + `"ai": "not_configured", "hindsight": "not_configured"` |
| `POST` | `/api/v1/auth/register` | Public | Register agent user + create default preferences + issue JWT |
| `POST` | `/api/v1/auth/login` | Public (5/min) | Verify bcrypt password + issue JWT |
| `GET` | `/api/v1/auth/me` | JWT | Current authenticated user |
| `GET` | `/api/v1/customers` | JWT | List customers |
| `GET` | `/api/v1/customers/{customer_id}` | JWT | Get customer by string ID |
| `GET` | `/api/v1/orders` | JWT | List orders (optional `?customer_id=`) |
| `GET` | `/api/v1/orders/{order_id}` | JWT | Get order |
| `PATCH` | `/api/v1/orders/{order_id}` | JWT | Update `refund_status`, `replacement_status`, `status` |
| `GET` | `/api/v1/tickets` | JWT | List tickets (optional `?customer_id=`) |
| `POST` | `/api/v1/tickets` | JWT | Create ticket + activity |
| `GET` | `/api/v1/tickets/{ticket_id}/messages` | JWT | List ticket messages |
| `POST` | `/api/v1/tickets/{ticket_id}/messages` | JWT | Add agent message |
| `GET` | `/api/v1/commitments` | JWT | List commitments |
| `POST` | `/api/v1/commitments` | JWT | Create commitment + activity |
| `PATCH` | `/api/v1/commitments/{commitment_id}` | JWT | Update non-verified commitment |
| `DELETE` | `/api/v1/commitments/{commitment_id}` | JWT | Delete non-verified commitment |
| `POST` | `/api/v1/commitments/{commitment_id}/verify` | JWT | Record manual verification result (`Fulfilled`/`Failed`/`Insufficient Evidence`) |
| `GET` | `/api/v1/memories` | JWT | List SQLite memory records |
| `POST` | `/api/v1/memories/retain/{commitment_id}` | JWT | Persist verified commitment outcome into `memories` table |
| `GET` | `/api/v1/memories/recall` | JWT | Filter SQLite `memories` by `category` / `department` |
| `GET` | `/api/v1/lessons` | JWT | List lessons |
| `POST` | `/api/v1/lessons` | JWT | Create lesson |
| `POST` | `/api/v1/recommendations` | JWT | Deterministic recommendation from SQLite `memories` |
| `POST` | `/api/v1/recommendations/approve` | JWT | Log approval/rejection; optionally create `Pending` commitment |
| `GET` | `/api/v1/analytics/overview` | JWT | Aggregate counts from commitments/tickets/memories |
| `GET` | `/api/v1/activities` | JWT | List activity feed |
| `GET` | `/api/v1/notifications` | JWT | List notifications |
| `GET` | `/api/v1/settings/preferences` | JWT | Get user preferences |
| `PUT` | `/api/v1/settings/preferences` | JWT | Update user preferences |

---

## 5. Existing Frontend Pages & Routes (`frontend/frontend/src/routes/AppRoutes.tsx`)

| Route Path | Component & Source File | Backend API Integration Status (`VITE_API_MODE=backend`) |
|---|---|---|
| `/login` | `LoginPage` (`pages/LoginSettings.tsx`) | Calls `POST /api/v1/auth/login` in backend mode; skips in demo mode. *(Duplicate unused `pages/Login.tsx` exists.)* |
| `/dashboard` | `DashboardPage` (`pages/AllPages.tsx`) | Reads from `PromiseKeeperContext` (initial fetch only; never calls `GET /api/v1/analytics/overview`). |
| `/workflow` | `WorkflowPage` (`pages/WorkflowPages.tsx`) | Calls `verifyCommitment` & `retainCommitment` via context; stage copy/pins are local state. |
| `/support` | `SupportPage` (`pages/AllPages.tsx`) | Calls `addTicket`, `addMessage`, `createCommitment` via context. **Does NOT fetch `/tickets/{id}/messages` (`GET`)** and **does NOT call any AI support endpoint** (uses local memory filter). |
| `/customers` | `CustomerProfilesPage` (`pages/AllPages.tsx`) | Reads `customers`, `orders`, `tickets`, `commitments`, `memories` from context. |
| `/orders` | `OrdersPage` (`pages/AllPages.tsx`) | Calls `PATCH /api/v1/orders/{id}` via `updateOrder`. |
| `/commitments` & `/promises` | `CommitmentsPage` (`pages/AllPages.tsx`) | Calls `POST`, `PATCH`, `POST .../verify` on `/api/v1/commitments`. **No `DELETE` UI action**. |
| `/verification` | `WorkflowPage initialStage={2}` (`pages/WorkflowPages.tsx`) | Same as `/workflow` opened to Verify stage. |
| `/memory` | `MemoryCenterPage` (`pages/WorkflowPages.tsx`) | Retain calls `POST /api/v1/memories/retain/{id}`; Reflect calls `POST /api/v1/lessons`. **Recall tab sorts local array instead of calling `GET /api/v1/memories/recall`**. |
| `/resolution-intelligence` | `ResolutionIntelligencePage` (`pages/WorkflowPages.tsx`) | Hardcodes active complaint (`Priya Sharma · ORD-88213`) and 3 static recommendation strings. **Does NOT call `POST /api/v1/recommendations` or `/recommendations/approve`**; approval calls `createCommitment` directly. |
| `/insights` & `/operations` | `OperationalInsightsPage` (`pages/WorkflowPages.tsx`) | Failed/success KPIs computed from context commitments; recurring problems, SVG chart, and department percentages (44%/31%/25%) are **hardcoded**. |
| `/settings` | `SettingsPage` (`pages/LoginSettings.tsx`) | Saves preferences to `localStorage` only. **Does NOT call `GET`/`PUT /api/v1/settings/preferences`**. |
| `*` | `NotFoundPage` (`pages/AllPages.tsx`) | Static 404 screen. |

---

## 6. Dependencies & Configuration Audit

1. **`promise-keeper-integration/backend/requirements.txt`** (and `promisekeeper/backend/requirements.txt`):
   - Lists: `fastapi`, `uvicorn`, `sqlalchemy`, `psycopg[binary]`, `python-dotenv`, `email-validator`, `hindsight-client`.
   - **Broken dependency:** `groq` is **missing** from `requirements.txt`, despite `app/services/groq_service.py` importing `from groq import Groq` at module import time.
   - **Unpinned versions:** All 7 packages lack version pins.
2. **`customer-support-agent/requirements.txt`** (also duplicated at `promise-keeper-integration/requirements.txt`):
   - Pinned transitive freeze (31 packages) including `groq==1.7.0`, `hindsight-client==1.3.2`, `pydantic==2.14.4`, `python-dotenv==1.2.4`. Note: **does not include `fastapi`, `uvicorn`, or `sqlalchemy`**.
3. **`frontend/backend/requirements.txt`**:
   - Cleanly pinned (11 packages): `fastapi==0.115.12`, `uvicorn[standard]==0.34.2`, `sqlalchemy==2.0.41`, `alembic==1.16.1`, `pydantic[email]==2.11.5`, `python-dotenv==1.1.0`, `bcrypt==4.3.0`, `PyJWT==2.10.1`, `slowapi==0.1.9`, `httpx==0.28.1`, `pytest==8.4.0`. Lacks `groq` and `hindsight-client`.
4. **`frontend/frontend/package.json`**:
   - React `^19.3.1`, Vite `^8.4.4`, TypeScript `^7.1.2`, React Router `^7.18.8`, `lucide-react` `^1.94.0`. No `node_modules` directory currently installed; `dist/` build output exists. No test runner installed.
5. **Environment Files (keys verified only, values redacted):**
   - `promisekeeper/backend/.env` & `customer-support-agent/.env`: Present on disk with `GROQ_API_KEY`, `HINDSIGHT_API_KEY`, `HINDSIGHT_BASE_URL` (plus `HINDSIGHT_BANK_ID`, `DATABASE_URL` in `promisekeeper/backend/.env`).
   - `promise-keeper-integration/backend/.env.example`: Defines `DATABASE_URL`, `GROQ_API_KEY`, `HINDSIGHT_API_KEY`, `HINDSIGHT_BASE_URL`, `HINDSIGHT_BANK_ID`. (No `.env` exists in `promise-keeper-integration/backend/`.)
   - `frontend/backend/.env.example`: Defines `DATABASE_URL`, `JWT_SECRET`, `JWT_ALGORITHM`, `JWT_EXPIRE_MINUTES`, `CORS_ORIGINS`, `GROQ_API_KEY`, `HINDSIGHT_API_URL` *(note naming mismatch: `HINDSIGHT_API_URL` vs `HINDSIGHT_BASE_URL` used everywhere else)*, `HINDSIGHT_API_KEY`. (No `.env` exists in `frontend/backend/`.)
   - `frontend/frontend/.env.example`: Defines `VITE_API_BASE_URL=http://127.0.0.1:8000`, `VITE_API_TIMEOUT_MS=10000`, `VITE_API_MODE=demo`. (No `.env` exists, so frontend defaults to `demo` mode.)

---

## 7. Existing Tests & Coverage Audit

| Location | Test Files | Test Framework | Execution / Validity Status |
|---|---|---|---|
| `frontend/backend/` | `test_api.py` (5 tests) | `pytest` + `TestClient` | Valid pytest suite covering `/api/v1/health`, `/auth/register` + `/auth/me`, unauthorized `/customers`, commitment create + verify, invalid commitment. `.pytest_cache` present (`SUBMISSION_REPORT.md` reports 5/5 passed). Missing coverage for login, rate limits, orders, tickets/messages, memories, lessons, recommendations, analytics, preferences, delete. |
| `promise-keeper-integration/backend/` (and `promisekeeper/backend/`) | 10 `test_*.py` scripts | None (top-level procedural `print()` scripts) | **Not pytest-compatible** (execute live calls on import). **2 scripts are broken** (`test_hindsight.py`, `test_hindsight_operations.py` reference nonexistent `BANK_ID` and wrong `retain_memory`/`recall_memory` signatures). Remaining 8 require live Groq/Hindsight API keys and pre-seeded `customer_id=2` in SQLite. |
| `frontend/frontend/` | None | None | **0% automated test coverage.** |
| `customer-support-agent/` | None | None | **0% automated test coverage.** |
| `PromiseKeeperAI/` | None | None | **0% automated test coverage.** |

---

## 8. Current Application Startup Process

There is **no unified startup script, Docker Compose, or single entry point**. Currently, each standalone piece starts separately:

1. **Integration Backend (`promise-keeper-integration/backend/`):**
   ```powershell
   cd promise-keeper-integration/backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   pip install groq  # Missing from requirements.txt!
   # Create .env with GROQ_API_KEY and HINDSIGHT_API_KEY (crashes on import without them)
   python -m uvicorn app.main:app --reload
   ```
2. **Member 2 CLI Agent (`customer-support-agent/` or root of `promise-keeper-integration/`):**
   ```powershell
   cd customer-support-agent
   .\venv\Scripts\activate
   python setup_memory.py
   python support_agent.py
   ```
3. **Frontend + Companion Backend (`frontend/`):**
   - Backend (port `8000` — conflicts with Integration Backend if run simultaneously):
     ```powershell
     cd frontend/backend
     pip install -r requirements.txt
     uvicorn main:app --reload --host 127.0.0.1 --port 8000
     ```
   - Frontend (port `5173`, defaults to `demo` mode unless `.env` sets `VITE_API_MODE=backend`):
     ```powershell
     cd frontend/frontend
     npm install
     npm run dev
     ```
4. **PromiseKeeperAI Prototype (`PromiseKeeperAI/`):**
   ```powershell
   cd PromiseKeeperAI
   uvicorn backend.main:app --reload
   ```

---

## 9. Checkpoint: Missing, Incomplete, or Disconnected Components

1. **Disconnected UI ↔ Core AI/Memory Backend:** `frontend/frontend/` is wired to `frontend/backend/` (`/api/v1/*` with mock AI/memory), completely disconnected from `promise-keeper-integration/backend/` (`/api/*` with live Groq + Hindsight).
2. **Unmerged Branch:** `origin/feature/promise-memory-routes` (`f07c817`) containing `/promise/*`, `/memory/*`, and `/customer/*` routes has not been merged into `promise-keeper-integration/main`.
3. **No Unified Database Model:** Three incompatible SQLite schemas exist (`promisekeeper.db` 7 tables int PKs; `frontend/backend` 12 tables string PKs; `promises.db` 1 raw table).
4. **No Live AI in Frontend:** `SupportPage` has no live chat-to-Groq endpoint call; `ResolutionIntelligencePage` uses 3 hardcoded recommendation strings; `MemoryCenterPage` Recall/Reflect never call Hindsight.
5. **No Authentication / CORS on Core Integration Backend:** `promise-keeper-integration/backend` lacks JWT auth, CORS, and rate limiting.
6. **46 Empty Frontend Files:** Component library, type definitions, mock data files, `AuthContext.tsx`, `useTheme.ts`, and per-page modules in `frontend/frontend/src/` are 0-byte stubs while logic is bundled into `AllPages.tsx`, `WorkflowPages.tsx`, and `PromiseKeeperContext.tsx`.
7. **Missing `groq` Dependency & Empty Alembic Migration:** `promise-keeper-integration/backend/requirements.txt` omits `groq`; `frontend/backend/migrations/versions/712f9b619c44_initial_schema.py` is empty (`pass`).
8. **Post-Login Data Reload Bug:** In `PromiseKeeperContext.tsx`, backend data is only fetched on initial mount if `pk_access_token` is already in `localStorage`; logging in via `/login` does not trigger a data fetch without a manual page reload.
9. **Missing `Refund` Model in `frontend/backend/` & Missing Ticket `messages` in `promise-keeper-integration/backend/`.**
10. **No End-to-End or Frontend Automated Tests** and broken/non-pytest scripts in `promise-keeper-integration/backend/`.
