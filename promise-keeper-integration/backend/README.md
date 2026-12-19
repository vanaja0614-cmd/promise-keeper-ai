# PromiseKeeper AI — Unified Backend

Unified FastAPI backend for PromiseKeeper AI integrating authentication, customer profiles, orders, refunds, support tickets, commitment verification, Groq support AI, and Hindsight customer memory.

## Tech Stack
- Python 3.13+ (verified on Python 3.14.5)
- FastAPI + Uvicorn
- SQLite + SQLAlchemy + Alembic migrations
- Argon2id + JWT Authentication (`PyJWT` / HMAC-SHA256)
- Groq API (AI response generation) & Hindsight AI (customer memory)

## Clean Environment Setup

### 1. Create and activate a virtual environment

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install backend dependencies

```powershell
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy `.env.example` to `.env` and replace placeholder values locally (never commit `.env`):

```powershell
Copy-Item .env.example .env
```

Required / supported variables:
- `DATABASE_URL` (`sqlite:///./promisekeeper.db`)
- `JWT_SECRET` (random 32+ character secret; required in `ENV=production`)
- `JWT_ALGORITHM` (`HS256`), `JWT_EXPIRE_MINUTES` (`60`)
- `CORS_ORIGINS` (`http://localhost:5173,http://127.0.0.1:5173`)
- `GROQ_API_KEY`, `GROQ_MODEL` (optional locally; AI endpoints degrade safely when unconfigured)
- `HINDSIGHT_API_KEY`, `HINDSIGHT_BASE_URL`, `HINDSIGHT_BANK_ID` (optional locally; memory endpoints fall back cleanly to SQLite)
- `SEED_DEMO_DATA` (`true` for local demo records)

### 4. Initialize the database

Run SQLite migrations explicitly (also executed automatically during FastAPI startup):

```powershell
python -c "from app.database import engine; from app.services.migrations import run_migrations; run_migrations(engine)"
```

Or using Alembic when installed in the virtual environment:

```powershell
alembic upgrade head
```

### 5. Start the backend

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## API & Health Verification

- Health check: `GET http://127.0.0.1:8000/health`
- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

## Automated Tests

```powershell
python -m pytest test_unified_api.py test_auth.py test_ai_integration.py test_functional_qa.py test_cross_module_api.py -v
```
