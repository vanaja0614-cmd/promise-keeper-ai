# PromiseKeeper AI — Team Contribution Map

**Audit Date:** 2026-12-19  
**Evidence Sources:** Git commit histories in [`promise-keeper-integration/`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/README.md) and [`promisekeeper/`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promisekeeper/README.md), branch refs, source file structure, and workspace documentation.

---

## 1. Attribution Summary

| Team Member / Identity | Verified Git Author / Source | Assigned / Observed Contributions | Workspace Location(s) | Integration Status |
|---|---|---|---|---|
| **incuxaiwork** (`incuxai.work@gmail.com`) | Commit `da2bf0f` (`first commit`, 2026-12-18 18:04 +0530) in `promisekeeper` & `promise-keeper-integration` | Core FastAPI backend (`app/main.py`, `database.py`, 7-table `models.py`, `schemas.py`), 8 API routers (`customers`, `orders`, `refunds`, `tickets`, `commitments`, `resolutions`, `audit`, `ai_support`), AI & memory services (`groq_service.py`, `hindsight_service.py`, `customer_context_service.py`, `support_ai_service.py`), 10 `test_*.py` scripts | `promisekeeper/backend/`, `promise-keeper-integration/backend/` | On `main` in `promise-keeper-integration`, but missing `groq` in `requirements.txt` and disconnected from `frontend/` |
| **Manju Sravya** (`24nn1a4456@gmail.com`, GitHub `24nn1a4456-ai`) & **"Member 2"** (`Your Name <your.email@example.com>`) | Commit `3897350` (`Update README.md`, 2026-12-18 18:42 +0530) by Manju Sravya; Commit `c731e6f` (`Add Member 2 Customer Support Agent`, 2026-12-19 15:25 +0530) on branch `24nn1a4456-ai/member-2-customer-support-agent` | Initial `README.md`; Standalone CLI Customer Support Agent (`setup_memory.py`, `support_agent.py`, `requirements.txt`, `.gitignore`) using Groq (`openai/gpt-oss-120b`) + Hindsight (`promise-keeper-support` bank, `user:{id}` tags) | `customer-support-agent/`, root of `promise-keeper-integration/` | Merged into `promise-keeper-integration/main` via PR #2 (`3459e9c`) at repo root, but not integrated into FastAPI backend |
| **Parimi.Venkata Pranathi** (`pranathiparimi3108@gmail.com`) | Commit `f07c817` (`Add promise tracking and Hindsight memory routes`, 2026-12-18 20:34 +0530) on branch `origin/feature/promise-memory-routes`; matching standalone `PromiseKeeperAI/` | Promise tracking & Hindsight memory API (`/memory/retain`, `/memory/recall`, `/memory/reflect`, `/promise/track`, `/promise/check`, `/promise/status`, `/promise/history`, `/customer/insights`, `/customer/personalized-response`), raw SQLite `promise_db.py` (`promises.db`), `promise_hindsight_service.py` (`promisekeeper-memory` bank, `customer:{id}` tags) | `PromiseKeeperAI/backend/`, `promise-keeper-integration` branch `origin/feature/promise-memory-routes` | **Unmerged** — exists only on remote branch `origin/feature/promise-memory-routes` and standalone `PromiseKeeperAI/` |
| **neelimareddyboya-dot** (`neelimareddyboya@gmail.com`) | Commits `3459e9c` (PR #2 merge, 2026-12-19 15:37 +0530) & `1a12fa5` (`Update README.md`, 2026-12-19 15:42 +0530) | Repository integration (merged Member 2 PR #2) and comprehensive project `README.md` | `promise-keeper-integration/README.md` | Merged on `promise-keeper-integration/main` |
| **Unattributed in Git / Source** *(Frontend & Companion Backend)* | No `.git` folder and no author metadata in `frontend/` files (`package.json`, `*.md`, `*.py`, `*.tsx`) | Complete React/TypeScript/Vite frontend (`frontend/frontend/`) + companion JWT/SQLite FastAPI backend (`frontend/backend/`), Alembic setup, `seed.py`, `test_api.py`, `API_DOCUMENTATION.md`, `BACKEND_IMPLEMENTATION_REPORT.md`, `SUBMISSION_REPORT.md` | `frontend/frontend/`, `frontend/backend/`, `frontend/*.md` | Standalone in `frontend/`, not present in `promise-keeper-integration/` |

> **Attribution Note:** Only facts directly observable from Git commits, branch names, and repository files are listed above. Because `c731e6f` used an unconfigured local Git identity (`Your Name <your.email@example.com>`) under the `24nn1a4456-ai` fork/branch, and `frontend/` contains no `.git` history or author tags, exact assignment of `frontend/` vs. `Member 2` among the four team members should be confirmed by the team before Phase 2.

---

## 2. Detailed File-to-Contributor Mapping

### 2.1 Core FastAPI Backend (`incuxaiwork` — `da2bf0f`)
- **Database & Models:** `backend/app/database.py`, `backend/app/models.py`, `backend/app/schemas.py`
- **App Entry:** `backend/app/main.py`
- **Routes:**
  - `backend/app/routes/customers.py`
  - `backend/app/routes/orders.py`
  - `backend/app/routes/refunds.py`
  - `backend/app/routes/tickets.py`
  - `backend/app/routes/commitments.py` (includes `verify_commitment`)
  - `backend/app/routes/resolutions.py`
  - `backend/app/routes/audit.py`
  - `backend/app/routes/ai_support.py`
- **Services:**
  - `backend/app/services/customer_context_service.py`
  - `backend/app/services/groq_service.py`
  - `backend/app/services/hindsight_service.py`
  - `backend/app/services/support_ai_service.py`
- **Test Scripts:** `test_customer_context.py`, `test_customer_memory.py`, `test_groq.py`, `test_hindsight.py`, `test_hindsight_operations.py`, `test_latest_memory.py`, `test_memory_isolation.py`, `test_support_ai.py`, `test_ticket_memory.py`, `test_validation.py`.

### 2.2 Member 2 CLI Support Agent (`24nn1a4456-ai/member-2-customer-support-agent` — `c731e6f` / `customer-support-agent/`)
- `setup_memory.py` — Initializes Hindsight bank `"promise-keeper-support"`.
- `support_agent.py` — Interactive CLI loop: Hindsight recall (`user:{id}`) → Groq `openai/gpt-oss-120b` → Hindsight retain.
- `requirements.txt` & `.gitignore`.

### 2.3 Promise Tracking & Hindsight Reflection (`Parimi.Venkata Pranathi` — `f07c817` & `PromiseKeeperAI/`)
- **Standalone (`PromiseKeeperAI/backend/`):** `main.py`, `promise_db.py`, `memory/hindsight_service.py`, `promises.db`.
- **Refactored Integration Branch (`origin/feature/promise-memory-routes`):**
  - `backend/app/routes/promise_memory.py`
  - `backend/app/routes/promise_tracking.py`
  - `backend/app/services/promise_db.py`
  - `backend/app/services/promise_hindsight_service.py`
  - `backend/app/main.py` (modified to initialize `promise_db`, mount routers, and close `promise_hindsight_client`).

### 2.4 Integration & Documentation (`Manju Sravya` — `3897350`; `neelimareddyboya-dot` — `3459e9c`, `1a12fa5`)
- Merged PR #2 (`member-2-customer-support-agent` into `promise-keeper-integration/main`).
- Authored and updated `promise-keeper-integration/README.md`.

### 2.5 Frontend & Companion `/api/v1` Backend (`frontend/` — Unattributed in Git)
- **Frontend (`frontend/frontend/`):** React 19 + TS + Vite SPA (`AppRoutes.tsx`, `PromiseKeeperContext.tsx`, `AllPages.tsx`, `WorkflowPages.tsx`, `LoginSettings.tsx`, `api.ts`, layout components, CSS design system, and 46 empty scaffold files).
- **Companion Backend (`frontend/backend/`):** `main.py`, `models.py`, `schemas.py`, `security.py`, `database.py`, `seed.py`, `test_api.py`, `alembic.ini`, `migrations/`, plus `API_DOCUMENTATION.md`, `BACKEND_IMPLEMENTATION_REPORT.md`, `SUBMISSION_REPORT.md`.

---

## 3. Overlap & Duplication Matrix

| Capability | `promise-keeper-integration/backend` | `customer-support-agent` | `PromiseKeeperAI` / `feature/promise-memory-routes` | `frontend/backend` |
|---|---|---|---|---|
| **Hindsight Client** | `app/services/hindsight_service.py` (per-customer bank) | `support_agent.py` (`promise-keeper-support` bank) | `promise_hindsight_service.py` (`promisekeeper-memory` bank) | Not implemented (SQLite mock) |
| **Groq Client** | `app/services/groq_service.py` | `support_agent.py` | None (uses Hindsight `reflect`) | Not implemented |
| **Promise / Commitment DB** | `commitments` table (SQLAlchemy, int PK) | None | `promises` table (raw `sqlite3`, int PK) | `commitments` table (SQLAlchemy, string PK `COM-xxx`) |
| **FastAPI App** | `backend/app/main.py` (`/api/*`) | None (CLI only) | `PromiseKeeperAI/backend/main.py` | `frontend/backend/main.py` (`/api/v1/*`) |
