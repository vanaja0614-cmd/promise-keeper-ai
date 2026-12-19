# PromiseKeeper AI — Submission Report

## Status

- Frontend production build: passed.
- Backend pytest suite: 5 tests passed.
- FastAPI backend startup and health endpoint: passed.
- JWT registration, login and protected API checks: passed.
- SQLite persistence and synthetic seed: passed.
- Live commitment creation, failed verification, memory retain, recall, recommendation approval and approved commitment creation: passed.
- Desktop/mobile frontend route smoke testing: passed.

## Architecture

- React, TypeScript and Vite frontend.
- FastAPI, SQLAlchemy, SQLite and Alembic backend.
- JWT authentication and bcrypt password hashing.
- Pydantic validation, SlowAPI login limiting and restricted CORS.

## Startup

Frontend:

```powershell
cd frontend
npm install
npm run dev
```

Backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

## Frontend/backend functionality

- The frontend uses the configured FastAPI backend when `VITE_API_MODE=backend`.
- Demo/localStorage operations remain available in demo mode and are clearly synthetic.
- Backend customer, order, ticket, message, commitment, verification, memory, lesson, analytics and settings APIs are implemented.
- Sensitive operations remain labelled synthetic and require frontend/API approval controls.

## External AI status

Groq API and external Hindsight services are not configured or claimed as live integrations. Memory, recall and lesson behavior in this submission is implemented through persistent local SQLAlchemy records and deterministic backend logic.

## Security

- No real secrets are included.
- Real `.env` files are excluded.
- `.env.example` contains placeholders only.
- JWT, bcrypt, Pydantic, CORS and login rate limiting are configured.

## Remaining limitations

- No live Groq calls.
- No live external Hindsight service.
- No real carrier/billing/payment evidence provider.
- Cloud database and production deployment credentials require final configuration.
