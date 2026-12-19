# PromiseKeeper AI — Integration Risks Register

**Audit Date:** 2026-12-19  
**Scope:** Architectural, dependency, data, security, and testing risks identified across all five workspace directories prior to Phase 2 integration.

---

## Risk Summary

| ID | Severity | Area | Short Title |
|---|---|---|---|
| **R-01** | **Critical** | Architecture / API | Two incompatible FastAPI backends + disconnected frontend |
| **R-02** | **Critical** | Dependencies / Startup | Missing `groq` in `requirements.txt` & import-time crashes on missing `.env` keys |
| **R-03** | **Critical** | Git / Codebase | Unmerged `origin/feature/promise-memory-routes` branch & duplicate raw-SQLite `promises` table |
| **R-04** | **High** | AI / Hindsight Memory | Three incompatible Hindsight memory bank and tagging strategies |
| **R-05** | **High** | Frontend Integration | Post-login data load bug, bypassed APIs, hardcoded screens, and 46 empty stub files |
| **R-06** | **High** | Security & Auth | Zero auth/CORS on integration backend; `JWT_SECRET` fallback; conflicting `.env` keys |
| **R-07** | **Medium** | Database / Migrations | Empty Alembic migration, duplicate `create_all` / seeding at import time, no unified FK types |
| **R-08** | **Medium** | Testing | Broken & non-pytest scripts in integration backend; zero frontend/E2E tests |
| **R-09** | **Low** | Documentation | README structure mismatches (`customer-support-agent/`, `app/models/`), stale env defaults |

---

## Detailed Risk Analysis

### R-01 (Critical): Two Incompatible FastAPI Backends & Disconnected Frontend
- **Evidence:**
  - [`promise-keeper-integration/backend/app/main.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/main.py) mounts `/api/customers`, `/api/orders`, `/api/refunds`, `/api/tickets`, `/api/commitments`, `/api/resolutions`, `/api/audit`, `/api/ai` using **integer** primary keys (`1, 2, ...`).
  - [`frontend/backend/main.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/backend/main.py) mounts `/api/v1/*` (`auth`, `customers`, `orders`, `tickets`, `commitments`, `memories`, `lessons`, `recommendations`, `analytics`, `activities`, `notifications`, `settings/preferences`) using **string** primary keys (`C-1042`, `ORD-88213`, `TKT-5001`, `COM-241`).
  - Both target port `8000` by default.
  - [`frontend/frontend/src/context/PromiseKeeperContext.tsx`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/src/context/PromiseKeeperContext.tsx) is hardcoded to `/api/v1/*` and string IDs, and defaults to `VITE_API_MODE=demo` (`localStorage`).
- **Impact:** The React frontend cannot communicate with `promise-keeper-integration/backend` (which holds the actual Groq + Hindsight + verification + refund/audit logic), and `frontend/backend` has no real AI or Hindsight services.
- **Mitigation (Phase 2):** Designate one canonical FastAPI backend, reconcile the schema (IDs, entities, endpoints), and migrate/wire the frontend to unified endpoints.

### R-02 (Critical): Broken Dependency Manifest & Import-Time Startup Crashes
- **Evidence:**
  - [`promise-keeper-integration/backend/requirements.txt`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/requirements.txt) omits `groq`, even though [`groq_service.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/services/groq_service.py) executes `from groq import Groq` at top level.
  - Both `groq_service.py` (line 11) and [`hindsight_service.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/services/hindsight_service.py) (line 17) raise `RuntimeError` during module import if `GROQ_API_KEY` or `HINDSIGHT_API_KEY` is missing.
- **Impact:** Installing `promise-keeper-integration/backend/requirements.txt` in a fresh environment fails with `ModuleNotFoundError: No module named 'groq'`. Even with `groq` installed, the FastAPI app and OpenAPI docs cannot boot or run offline unit tests if either external API key is absent.
- **Mitigation (Phase 2):** Add `groq` (and pin versions) to `requirements.txt`; refactor AI/memory clients to lazy initialization with graceful degradation/health reporting when keys are unconfigured.

### R-03 (Critical): Unmerged Feature Branch & Competing `promises` Database
- **Evidence:**
  - Commit `f07c817` (`Parimi.Venkata Pranathi`) sits on unmerged remote branch `origin/feature/promise-memory-routes` in `promise-keeper-integration/` and is duplicated in standalone [`PromiseKeeperAI/`](file:///c:/Users/mouni/Downloads/Customer-support-agent/PromiseKeeperAI/backend/main.py).
  - It creates and queries a separate SQLite file (`promises.db`) via raw `sqlite3` (`promise_db.py`) with a `promises` table (`status` values `Pending`/`Fulfilled`/`Missed` and `promised_by` ISO date string), completely isolated from SQLAlchemy's `commitments` table (`status` values `pending`/`completed`/`failed`, `due_date` DateTime) in `models.py`.
- **Impact:** Merging `origin/feature/promise-memory-routes` directly would create two disconnected promise/commitment stores in the same backend (`commitments` in SQLAlchemy vs `promises` in raw SQLite) and two separate Hindsight clients (`hindsight_service.py` + `promise_hindsight_service.py`).
- **Mitigation (Phase 2):** Consolidate `/promise/check` overdue logic and `/memory/retain|recall|reflect` + `/customer/insights|personalized-response` behavior onto the unified SQLAlchemy `Commitment` model and single Hindsight service.

### R-04 (High): Three Incompatible Hindsight Memory Bank & Tagging Architectures
- **Evidence:**
  1. `promise-keeper-integration/backend/app/services/hindsight_service.py`: creates **per-customer banks** `promisekeeper-customer-{customer_id}` (integer ID) with **no tags**.
  2. `customer-support-agent/support_agent.py`: uses a **single shared bank** `"promise-keeper-support"` with `tags=[f"user:{customer_id}"]` and `tags_match="any_strict"`.
  3. `PromiseKeeperAI/` & `origin/feature/promise-memory-routes` (`promise_hindsight_service.py`): uses a **single shared bank** `"promisekeeper-memory"` (or `HINDSIGHT_BANK_ID`) with `tags=[f"customer:{customer_id}"]` and `tags_match="all_strict"`.
- **Impact:** Memories retained by one team member's module are completely invisible to the other two modules, and customer ID formats (`1` vs `"CUST-1001"` vs `"C-1042"`) do not match.
- **Mitigation (Phase 2):** Standardize on a single Hindsight bank ID / isolation pattern and consistent customer ID format across all services.

### R-05 (High): Frontend Integration Gaps, Post-Login Bug, & Dead Code
- **Evidence:**
  - **Post-login reload bug:** `PromiseKeeperProvider` mounts in `App.tsx` above `/login`, and its `useEffect(..., [])` skips fetching `/api/v1/*` if `pk_access_token` is absent at mount time. Navigating from `LoginPage` to `/dashboard` leaves initial mock data on screen until manual browser refresh.
  - **Bypassed backend APIs:** Frontend never calls `GET /api/v1/tickets/{id}/messages`, `GET /api/v1/memories/recall`, `POST /api/v1/recommendations`, `POST /api/v1/recommendations/approve`, `GET /api/v1/analytics/overview`, `GET/PUT /api/v1/settings/preferences`, or `DELETE /api/v1/commitments/{id}`.
  - **Hardcoded UI:** `ResolutionIntelligencePage` hardcodes complaint `ORD-88213` and 3 static recommendation strings; `OperationalInsightsPage` hardcodes recurring failure numbers (`6 of 9`, `4 cases`, `81%`), SVG trend line, and department breakdown (`44%`/`31%`/`25%`).
  - **Dead scaffolding:** 46 empty 0-byte `.ts`/`.tsx` files in `frontend/frontend/src/`, plus unused duplicate [`pages/Login.tsx`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/src/pages/Login.tsx).
- **Mitigation (Phase 2):** Fix auth state reactivity (`AuthContext`), wire all pages to live backend APIs, remove or populate empty scaffold files after team sign-off.

### R-06 (High): Security, Auth, CORS, & Env Variable Inconsistencies
- **Evidence:**
  - `promise-keeper-integration/backend` and `PromiseKeeperAI` have **no authentication**, **no CORS middleware** (blocks browser requests from `http://localhost:5173`), **no rate limiting**, and return raw `str(error)` in `500` responses (`PromiseKeeperAI/backend/main.py`, `/health/database`).
  - `frontend/backend/security.py` defaults `JWT_SECRET` to `"change-this-local-development-secret"` if unset.
  - `frontend/backend/.env.example` names the Hindsight URL `HINDSIGHT_API_URL`, whereas `customer-support-agent` and `promise-keeper-integration/backend` use `HINDSIGHT_BASE_URL`.
  - Live `.env` files exist on disk in `promisekeeper/backend/.env` and `customer-support-agent/.env`.
- **Mitigation (Phase 2):** Apply JWT auth, CORS (`http://localhost:5173`), rate limiting, and sanitized error handlers to the unified backend; standardize env var names (`HINDSIGHT_BASE_URL`); enforce explicit `JWT_SECRET` in non-demo environments and ensure `.env` remains gitignored.

### R-07 (Medium): Empty Alembic Migration & Import-Time DB Side Effects
- **Evidence:**
  - [`frontend/backend/migrations/versions/712f9b619c44_initial_schema.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/backend/migrations/versions/712f9b619c44_initial_schema.py) contains only `pass` in both `upgrade()` and `downgrade()`.
  - `frontend/backend/main.py` runs `Base.metadata.create_all` and `seed_demo()` both at module import time (lines 18–23) and in `@app.on_event("startup")` (lines 36–43, deprecated FastAPI pattern).
  - `frontend/backend/models.py` uses `datetime.utcnow` (deprecated in Python 3.12+) and stores `Order.items` as pipe-delimited text and `Commitment.history` / `Lesson.supporting_memory_ids` as JSON-encoded `Text` strings.
- **Mitigation (Phase 2):** Generate real Alembic migrations from unified models; move initialization exclusively into FastAPI `lifespan`; use timezone-aware UTC timestamps.

### R-08 (Medium): Broken & Non-Pytest Test Coverage
- **Evidence:**
  - 2 of 10 scripts in `promise-keeper-integration/backend/` (`test_hindsight.py`, `test_hindsight_operations.py`) reference `BANK_ID` (removed from `hindsight_service.py`) and omit the required `customer_id` parameter, so they crash on execution.
  - All 10 scripts run top-level code on import without `pytest` functions or assertions, risking accidental live Groq/Hindsight API calls if `pytest` discovers them.
  - `frontend/backend/test_api.py` has 5 valid pytest tests, leaving 18+ endpoints untested, and uses the default SQLite file rather than an isolated test DB.
  - `frontend/frontend/` has zero unit/component/E2E tests.
- **Mitigation (Phase 2):** Replace top-level test scripts with mocked `pytest` unit/integration tests using isolated temporary SQLite DBs; add Vitest/Playwright smoke tests for the frontend.

### R-09 (Low): Documentation Drift Across READMEs
- **Evidence:**
  - `promise-keeper-integration/README.md` depicts `customer-support-agent/` as a subfolder and `backend/app/models/`, `backend/app/schemas/` as directories; in reality `support_agent.py`/`setup_memory.py` sit at the repo root and `models.py`/`schemas.py` are single files.
  - `frontend/frontend/README.md` lists `VITE_API_BASE_URL=http://localhost:8000` without `VITE_API_MODE`, while `.env.example` uses `http://127.0.0.1:8000` and `VITE_API_MODE=demo`.
- **Mitigation (Phase 2):** Update root `README.md` and setup instructions after repository consolidation.
