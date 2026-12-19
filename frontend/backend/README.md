# PromiseKeeper AI Backend

FastAPI backend with SQLite persistence, JWT authentication, commitments, tickets, verification, memories, lessons, activities, notifications, preferences, and demo analytics.

## Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Set a strong `JWT_SECRET` in `.env`. Never commit `.env`.

## Database

The default database is `backend/promisekeeper.db`. SQLAlchemy creates tables automatically on startup and seeds synthetic demo records only when the database is empty. For production, set `DATABASE_URL` to a persistent database.

## API documentation

Open `http://127.0.0.1:8000/docs` for Swagger UI and `http://127.0.0.1:8000/redoc` for Redoc.

## Authentication

Register: `POST /api/v1/auth/register`

Login: `POST /api/v1/auth/login`

Use the returned bearer token:

```http
Authorization: Bearer <access-token>
```

Login attempts are rate-limited to five requests per minute per IP.

## Primary endpoints

- `GET /api/v1/health`
- `GET /api/v1/customers`
- `GET /api/v1/orders`
- `GET /api/v1/tickets`
- `POST /api/v1/tickets`
- `GET /api/v1/tickets/{ticket_id}/messages`
- `POST /api/v1/tickets/{ticket_id}/messages`
- `GET /api/v1/commitments`
- `POST /api/v1/commitments`
- `PATCH /api/v1/commitments/{commitment_id}`
- `DELETE /api/v1/commitments/{commitment_id}`
- `POST /api/v1/commitments/{commitment_id}/verify`
- `GET /api/v1/memories`
- `POST /api/v1/memories/retain/{commitment_id}`
- `GET /api/v1/memories/recall`
- `GET /api/v1/lessons`
- `POST /api/v1/lessons`
- `POST /api/v1/recommendations`
- `POST /api/v1/recommendations/approve`
- `GET /api/v1/analytics/overview`
- `GET /api/v1/activities`
- `GET /api/v1/notifications`
- `GET /api/v1/settings/preferences`
- `PUT /api/v1/settings/preferences`

## Migrations

```powershell
alembic upgrade head
alembic revision --autogenerate -m "describe change"
```

## Test

```powershell
pytest -q
```
