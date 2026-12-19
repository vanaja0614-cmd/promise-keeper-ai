# PromiseKeeper AI — Module Dependency Map (Phase 3)

**Date:** 2026-12-19  
**Purpose:** Visualizes target internal dependencies, third-party package ownership, and resolution of existing broken/import-time dependencies.

---

## 1. Unified Dependency Graph

```mermaid
flowchart TD
    subgraph FE["Frontend (frontend/frontend)"]
        FE_Main["main.tsx / App.tsx"]
        FE_Routes["routes/AppRoutes.tsx"]
        FE_Auth["context/AuthContext.tsx"]
        FE_Ctx["context/PromiseKeeperContext.tsx"]
        FE_Pages["pages/* (AllPages, WorkflowPages, LoginSettings)"]
        FE_API["services/api.ts"]

        FE_Main --> FE_Routes
        FE_Routes --> FE_Pages
        FE_Pages --> FE_Auth
        FE_Pages --> FE_Ctx
        FE_Auth --> FE_API
        FE_Ctx --> FE_API
    end

    subgraph Core["Backend Core (app/core)"]
        Config["core/config.py"]
        Security["core/security.py (PyJWT, bcrypt, SlowAPI)"]
        Errors["core/errors.py (Sanitized Handlers)"]
        DB["database.py (Engine, SessionLocal, Base)"]
    end

    subgraph Routers["Backend Routers (app/routes)"]
        R_Auth["auth.py (/api/v1/auth)"]
        R_Cust["customers.py (/api/v1/customers & /api/customers)"]
        R_Ord["orders.py + refunds.py"]
        R_Tkt["tickets.py (tickets + messages)"]
        R_Com["commitments.py + promise_tracking.py"]
        R_Mem["memories.py + promise_memory.py + lessons.py"]
        R_AI["ai_support.py + recommendations.py"]
        R_Ops["analytics.py + audit.py + settings.py"]
    end

    subgraph Services["Backend Services (app/services)"]
        S_Ctx["customer_context_service.py"]
        S_Sup["support_ai_service.py"]
        S_Ver["verification_service.py"]
        S_Rec["recommendation_service.py"]
        S_Groq["groq_service.py (Lazy Client)"]
        S_Hind["hindsight_service.py (Lazy Client)"]
        S_Seed["seed.py (Dev Demo Seeder)"]
    end

    Models["app/models.py + app/schemas.py"]
    ExtGroq["External: Groq Cloud SDK"]
    ExtHind["External: Hindsight Client SDK"]
    SQLDB[("SQLite / PostgreSQL + Alembic")]

    FE_API -->|"HTTP /api/v1/*"| Routers
    Routers --> Security
    Routers --> Services
    Routers --> Models
    Services --> Models
    Services --> Config
    S_Sup --> S_Ctx
    S_Sup --> S_Groq
    S_Sup --> S_Hind
    S_Rec --> S_Hind
    S_Rec --> S_Groq
    S_Groq --> ExtGroq
    S_Hind --> ExtHind
    Models --> DB
    DB --> SQLDB
    Config --> Security
    Config --> DB
```

---

## 2. Current vs. Target Module Mapping

| Existing Module | Current Location | Target Location in Unified Repo | Disposition / Action |
|---|---|---|---|
| React SPA | `frontend/frontend/` | `frontend/` | Keep as primary frontend; populate `AuthContext.tsx` and fix API wiring |
| Core FastAPI App | `promise-keeper-integration/backend/app/` | `backend/app/` | Canonical backend base |
| Auth & Security | `frontend/backend/security.py` | `backend/app/core/security.py` | Port JWT, bcrypt, `require_admin`; remove hardcoded `JWT_SECRET` fallback |
| Alembic Migrations | `frontend/backend/migrations/` | `backend/migrations/` | Port & generate real initial schema revision |
| Demo Seeder | `frontend/backend/seed.py` | `backend/app/services/seed.py` | Guard behind `SEED_DEMO_DATA=true` in dev only |
| Ticket Messages, Lessons, Activities, Notifications, Preferences, Analytics | `frontend/backend/main.py` & `models.py` | `backend/app/models.py` + modular `backend/app/routes/*` | Port into unified ORM and routers |
| Recommendations | `frontend/backend/main.py` | `backend/app/routes/recommendations.py` + `recommendation_service.py` | Upgrade to combine Hindsight recall/reflection + SQLite memory fallback |
| Promise Tracking & Reflection Routes | `origin/feature/promise-memory-routes` (`promise_memory.py`, `promise_tracking.py`) & `PromiseKeeperAI/` | `backend/app/routes/promise_memory.py` + `promise_tracking.py` | Merge and rewire to SQLAlchemy `Commitment` + unified `hindsight_service.py` |
| Raw `sqlite3` DB | `PromiseKeeperAI/backend/promise_db.py` & `promises.db` | Retired | Replaced by SQLAlchemy `Commitment` model |
| Duplicate Hindsight Services | `hindsight_service.py`, `promise_hindsight_service.py`, `support_agent.py` | Single `backend/app/services/hindsight_service.py` | Unified bank `HINDSIGHT_BANK_ID` + `customer:{public_id}` tags |
| Member 2 CLI Agent | `customer-support-agent/support_agent.py`, `setup_memory.py` | `cli/support_agent.py`, `cli/setup_memory.py` | Refactor to call unified `SupportAIService` or HTTP `/api/v1/ai/support` |

---

## 3. Package Dependencies (Target Consolidated Manifests)

### 3.1 Unified Backend (`backend/requirements.txt`)
Fixes the missing `groq` package in `promise-keeper-integration/backend/requirements.txt` and merges security/migration/test dependencies from `frontend/backend/requirements.txt`:

- **Web & Validation:** `fastapi==0.115.12`, `uvicorn[standard]==0.34.2`, `pydantic[email]==2.11.5`, `python-dotenv==1.1.0`
- **Database & Migrations:** `sqlalchemy==2.0.41`, `alembic==1.16.1`, `psycopg[binary]` *(for PostgreSQL prod)*
- **Security & Auth:** `bcrypt==4.3.0`, `PyJWT==2.10.1`, `slowapi==0.1.9`
- **AI & Memory:** `groq==1.7.0`, `hindsight-client==1.3.2`
- **Testing:** `pytest==8.4.0`, `httpx==0.28.1`

### 3.2 Frontend (`frontend/package.json`)
- **Runtime:** `react`, `react-dom`, `react-router-dom`, `lucide-react`
- **Build:** `typescript`, `vite`, `@vitejs/plugin-react`, `@types/react`, `@types/react-dom`
- **Testing (to add in Phase 4+):** `vitest`, `@testing-library/react`, `@testing-library/jest-dom`

---

## 4. Import-Time Coupling Fixes Required

1. **`groq_service.py` & `hindsight_service.py`:** Currently instantiate SDK clients and raise `RuntimeError` at module import time. Must move initialization into `get_groq_client()` / `get_hindsight_client()` called lazily inside request/service execution so `uvicorn`, Alembic, and offline `pytest` suites never crash when external keys are absent.
2. **`frontend/backend/main.py`:** Currently executes `Base.metadata.create_all()` and `seed_demo()` at module import time. Must move into FastAPI `lifespan` only.
3. **`promise-keeper-integration/backend/test_*.py`:** Currently execute live network/DB calls at module import time. Must be converted into isolated `pytest` test functions with mocked Groq/Hindsight clients and temporary SQLite databases.
